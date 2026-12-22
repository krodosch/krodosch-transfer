"""krodosch-transfer - Windows-GUI zum Kopieren von Dateien per USB auf ein iPad oder iPhone.

Nutzt pymobiledevice3 (GPL-3.0) und greift ueber den iOS-Dienst "House Arrest"
auf die Datei-Freigabe (Documents-Ordner) von Apps zu. Voraussetzung unter Windows:
Apple-Geraetetreiber (kommt mit iTunes bzw. der "Apple Geraete"-App aus dem Microsoft Store).
"""
from __future__ import annotations

import asyncio
import contextlib
import datetime
import gc
import io
import json
import os
import posixpath
import queue
import re
import shutil
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import uuid
from collections import deque
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

    BaseTk = TkinterDnD.Tk
    HAVE_DND = True
except Exception:  # Drag & Drop ist optional
    BaseTk = tk.Tk
    HAVE_DND = False

import sv_ttk
from PIL import Image, ImageDraw, ImageFont, ImageTk
from pymobiledevice3.exceptions import NoDeviceConnectedError
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.house_arrest import HouseArrestService
from pymobiledevice3.services.installation_proxy import InstallationProxyService
from pymobiledevice3.services.springboard import SpringBoardServicesService
from pymobiledevice3.usbmux import list_devices

from translations import LANGUAGES, TEXTS

DEV = "iPad/iPhone"
APP_TITLE = "krodosch-transfer"
APP_SUBTITLE = "USB file transfer for iPad and iPhone"
ROOT_DIR = "/Documents"
CHUNK = 4 * 1024 * 1024
TMP_PREFIX = ".ipt-"  # Zwischenname waehrend einer Uebertragung
TMP_SUFFIX = ".part"
SPACE_RESERVE = 100 * 1024 * 1024
NO_DEVICE = ("NoDeviceConnectedError", "DeviceNotFoundError", "ConnectionFailedToUsbmuxdError")


class Cancelled(Exception):
    pass


class TransferError(Exception):
    """Fehler mit bereits verstaendlichem Text."""


# --- Sprache --------------------------------------------------------------------
def system_language() -> str:
    """Sprache der Windows-Oberflaeche, sonst Englisch."""
    try:
        import ctypes
        import locale

        code = locale.windows_locale[ctypes.windll.kernel32.GetUserDefaultUILanguage()][:2]
    except Exception:  # noqa: BLE001
        code = "en"
    return code if code in LANGUAGES else "en"


LANG = system_language()


def T(key: str, n: int | None = None, **kw) -> str:
    """Text in der eingestellten Sprache; mit n wird zwischen Ein- und Mehrzahl gewaehlt."""
    if n is not None:
        kw["n"] = n
        key += "_1" if n == 1 or (n == 0 and LANG == "fr") else "_n"
    text = TEXTS[LANG].get(key) or TEXTS["en"][key]
    return text.format(**{"dev": DEV, **kw})


def shortcut(key: str) -> str:
    return f"{T('ctrl')}+{key}"


# --- Hilfsfunktionen ----------------------------------------------------------
def fmt_size(n: float) -> str:
    units = T("units").split()
    for i, unit in enumerate(units):
        if n < 1024 or i == len(units) - 1:
            return f"{n:.0f} {unit}" if i == 0 else f"{n:.1f} {unit}".replace(".", T("decimal"))
        n /= 1024
    return str(n)


def fmt_date(d) -> str:
    return d.strftime(T("date")) if d else ""


def fmt_eta(sec: float) -> str:
    if sec < 60:
        return T("eta_soon")
    if sec < 3600:
        return T("eta_min", m=round(sec / 60))
    return T("eta_h", h=int(sec // 3600), m=int(sec % 3600 // 60))


def natural_key(s: str):
    return [(0, int(p), "") if p.isdigit() and p.isascii() else (1, 0, p) for p in re.split(r"([0-9]+)", s.casefold())]


def kind_of(name: str, is_dir: bool) -> str:
    if is_dir:
        return T("kind_folder")
    ext = os.path.splitext(name)[1].lstrip(".").upper()
    return T("kind_ext", ext=ext) if ext else T("kind_file")


def is_temp(name: str) -> bool:
    return name.startswith(TMP_PREFIX) and name.endswith(TMP_SUFFIX)


def unique_name(name: str, taken: set) -> str:
    stem, ext = os.path.splitext(name)
    i = 2
    while f"{stem} ({i}){ext}" in taken:
        i += 1
    return f"{stem} ({i}){ext}"


def windows_name(name: str) -> str:
    """Zeichen ersetzen, die auf dem Geraet erlaubt sind, unter Windows aber nicht."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).rstrip(". ") or "_"
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name):
        name = "_" + name
    return name


def peak_space(files) -> int:
    """Hoechster zusaetzlicher Platzbedarf; files = [(neue Groesse, ersetzte Groesse)] in Kopierreihenfolge."""
    used = peak = 0
    for new, old in files:
        peak = max(peak, used + new)  # die alte Datei bleibt liegen, bis die neue vollstaendig ist
        used += new - old
    return peak


def friendly_error(e: BaseException) -> str:
    name = type(e).__name__
    text = str(e).strip().splitlines()[0] if str(e).strip() else ""
    if isinstance(e, TransferError):
        return text
    if name in NO_DEVICE:
        return T("err_no_device")
    if name in ("PasswordRequiredError", "PairingDialogResponsePendingError", "UserDeniedPairingError"):
        return T("err_locked")
    if "NO_SPACE" in str(e):
        return T("err_space")
    if "PERM_DENIED" in str(e):
        return T("err_denied")
    if name in ("TimeoutError", "CancelledError", "ConnectionTerminatedError", "ConnectionResetError", "IncompleteReadError"):
        return T("err_lost")
    return f"{name}: {text}" if text else name


# --- Zugriff auf das Geraet -----------------------------------------------------
class Backend:
    """asyncio-Loop in eigenem Thread.

    Zwei Warteschlangen: "browse" (Auflisten, Loeschen, ...) und "xfer" (Uebertragungen) mit je einer
    eigenen Verbindung, damit man waehrend einer Uebertragung weiterarbeiten kann.
    """

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.ui: queue.SimpleQueue = queue.SimpleQueue()  # Rueckrufe, die der UI-Thread ausfuehrt
        self.locks = {"browse": asyncio.Lock(), "xfer": asyncio.Lock()}
        self.ld_lock = asyncio.Lock()
        self.ld = None
        self.house: HouseArrestService | None = None
        self.xhouse: HouseArrestService | None = None
        self.xbundle: str | None = None
        self.house_bundle: str | None = None
        self.xsrc: HouseArrestService | None = None  # Quell-App beim Kopieren zwischen zwei Apps
        self.xsrc_bundle: str | None = None
        # asyncio haelt Tasks nur schwach; ohne eigene Referenz kann ein wartender Task weggeraeumt werden
        self._running: dict = {}

    def submit(self, coro_fn, ok=None, err=None, lane: str | None = "browse"):
        async def wrapped():
            task = asyncio.current_task()
            self._running[task] = lane
            try:
                if lane is None:
                    return await coro_fn()
                async with self.locks[lane]:
                    return await coro_fn()
            finally:
                self._running.pop(task, None)

        fut = asyncio.run_coroutine_threadsafe(wrapped(), self.loop)

        def done(f):
            try:
                result = f.result()
            except BaseException as e:  # noqa: BLE001
                if err:
                    self.ui.put(lambda e=e: err(e))
            else:
                if ok:
                    self.ui.put(lambda: ok(result))

        fut.add_done_callback(done)

    def abort_all(self):
        """Geraet ist weg: alles Wartende abbrechen (ausser der Geraete-Ueberwachung)."""

        def do():
            for task, lane in list(self._running.items()):
                if lane is not None:
                    task.cancel()

        self.loop.call_soon_threadsafe(do)

    async def list_usb(self):
        """Seriennummern aller per USB angeschlossenen iPhones/iPads."""
        return [d.serial for d in await list_devices() if d.is_usb]

    @staticmethod
    async def _close(service):
        if service is not None:
            try:
                await asyncio.wait_for(service.close(), 3)
            except Exception:  # noqa: BLE001  (Verbindung evtl. schon tot)
                pass

    # --- Geraet / Apps -------------------------------------------------
    async def connect(self, prefer: str | None = None):
        house, self.house = self.house, None
        await self._close(house)
        await self.drop_xfer()  # gehoert noch zum vorigen Geraet
        devices = await self.list_usb()
        if not devices:
            raise NoDeviceConnectedError()
        serial = prefer if prefer in devices else devices[0]
        async with self.ld_lock:
            old, self.ld = self.ld, None
            await self._close(old)
            self.ld = await create_using_usbmux(serial=serial)
            name = getattr(self.ld, "display_name", None) or DEV
            apps = await InstallationProxyService(self.ld).get_apps("User")
        result = []
        for bundle, info in apps.items():
            if info.get("UIFileSharingEnabled"):
                result.append((info.get("CFBundleDisplayName") or info.get("CFBundleName") or bundle, bundle))
        result.sort(key=lambda x: x[0].lower())
        return name, result, serial

    async def fetch_icons(self, bundles, deliver):
        """Holt die Home-Screen-Icons (PNG) der Apps; deliver(bundle, png_bytes) je Icon."""
        async with self.ld_lock:
            sb = SpringBoardServicesService(self.ld)
            try:
                for b in bundles:
                    try:
                        data = await asyncio.wait_for(sb.get_icon_pngdata(b), 5)
                    except asyncio.TimeoutError:  # haengende Anfrage: neue Verbindung, naechste App
                        await self._close(sb)
                        sb = SpringBoardServicesService(self.ld)
                        continue
                    except Exception:  # noqa: BLE001
                        continue
                    if data:
                        deliver(b, data)
            finally:
                await self._close(sb)

    async def _vend(self, bundle) -> HouseArrestService:
        async with self.ld_lock:
            return await asyncio.wait_for(HouseArrestService.create(self.ld, bundle, documents_only=True), 30)

    async def open_app(self, bundle, leftovers):
        """leftovers: Zwischendateien frueherer, unterbrochener Uebertragungen - werden entfernt."""
        house, self.house = self.house, None
        await self._close(house)
        self.house = await self._vend(bundle)
        self.house_bundle = bundle
        cleaned = []
        for path in leftovers:
            try:
                if await self.house.exists(path):
                    await self.house.rm(path)
                cleaned.append(path)
            except Exception:  # noqa: BLE001
                pass
        return cleaned

    @staticmethod
    async def _space(house):
        try:
            info = await house.get_device_info()
            return int(info["FSFreeBytes"]), int(info["FSTotalBytes"])
        except Exception:  # noqa: BLE001
            return None

    # --- Dateien ----------------------------------------------------------
    async def _entries(self, path, house=None):
        house = house or self.house
        rows = []
        for name in await house.listdir(path):
            if name in (".", "..") or is_temp(name):
                continue
            try:
                st = await house.stat(posixpath.join(path, name))
                rows.append((name, st.get("st_ifmt") == "S_IFDIR", st.get("st_size", 0), st.get("st_mtime")))
            except Exception:  # noqa: BLE001
                rows.append((name, False, 0, None))
        return rows

    async def list_dir(self, path):
        return await self._entries(path), await self._space(self.house)

    async def mkdir(self, path):
        if await self.house.exists(path):
            raise TransferError(T("err_name_exists"))
        await self.house.makedirs(path)

    async def rename(self, old, new):
        # rename ersetzt auf dem Geraet eine vorhandene Datei ohne Rueckfrage, deshalb vorher pruefen
        if await self.house.exists(new):
            raise TransferError(T("err_name_exists"))
        await self.house.rename(old, new)

    async def plan_move(self, sources, dest):
        """Fuer jede Quelle Angaben zum Ziel; "old" ist gesetzt, wenn der Name dort schon vergeben ist."""
        taken = set(await self.house.listdir(dest))
        items = []
        for src in sources:
            name = posixpath.basename(src)
            if not await self.house.exists(src):
                raise TransferError(T("err_gone", name=name))
            st = await self.house.stat(src)
            item = {"src": src, "dst": posixpath.join(dest, name), "is_dir": st.get("st_ifmt") == "S_IFDIR",
                    "size": st.get("st_size", 0), "mtime": st.get("st_mtime"), "old": None, "old_dir": False}
            if name in taken:
                old = await self.house.stat(item["dst"])
                item["old"], item["old_dir"] = (old.get("st_size", 0), old.get("st_mtime")), old.get("st_ifmt") == "S_IFDIR"
            items.append(item)
        return items, taken

    async def move(self, items):
        for src, dst, replace in items:
            if dst == src or dst.startswith(src + "/"):
                raise TransferError(T("err_into_self"))
            # rename ersetzt eine vorhandene Datei ohne Rueckfrage, deshalb vorher pruefen
            if not replace and await self.house.exists(dst):
                raise TransferError(T("err_dst_named", name=posixpath.basename(dst)))
            await self.house.rename(src, dst)

    async def remove(self, paths):
        for p in paths:
            await self.house.rm(p)

    # --- Uebertragungen planen ---------------------------------------------------
    async def plan_upload(self, items, remote_dir):
        def scan():
            dirs, files = [], []
            for p in items:
                if os.path.isdir(p):
                    base = posixpath.join(remote_dir, os.path.basename(p.rstrip("\\/")))
                    for root, _ds, fs in os.walk(p):
                        rel = os.path.relpath(root, p).replace("\\", "/")
                        rdir = base if rel == "." else posixpath.join(base, rel)
                        dirs.append(rdir)
                        files += [(os.path.join(root, f), posixpath.join(rdir, f)) for f in fs]
                else:
                    files.append((p, posixpath.join(remote_dir, os.path.basename(p))))
            out = []
            for local, remote in files:
                st = os.stat(local)
                out.append({"src": local, "dst": remote, "size": st.st_size,
                            "mtime": datetime.datetime.fromtimestamp(st.st_mtime), "old": None})
            return dirs, out

        dirs, files = await asyncio.to_thread(scan)
        return {"dirs": dirs, "files": files, "taken": await self._mark_existing(files), "space": await self._space(self.house)}

    async def _mark_existing(self, files):
        """Traegt bei schon vorhandenen Zielen "old" ein; liefert die belegten Namen je Zielordner."""
        taken = {}
        for f in files:
            parent, name = posixpath.split(f["dst"])
            if parent not in taken:
                taken[parent] = set(await self.house.listdir(parent)) if await self.house.exists(parent) else set()
            if name in taken[parent]:
                st = await self.house.stat(f["dst"])
                f["old"], f["old_dir"] = (st.get("st_size", 0), st.get("st_mtime")), st.get("st_ifmt") == "S_IFDIR"
        return taken

    async def plan_copy(self, bundle, src_bundle, sources, dest):
        """Kopie auf dem Geraet, auch aus einer anderen App. Wird wie ein Upload in die Warteschlange gestellt."""
        if self.house_bundle != bundle:
            raise TransferError(T("err_app_changed"))
        same = src_bundle == bundle
        src_house = self.house if same else await self._vend(src_bundle)
        dirs, files = [], []

        def add(src, dst, size, mtime):
            files.append({"src": src, "dst": dst, "size": size, "mtime": mtime, "old": None, "src_bundle": src_bundle,
                          "move_to": posixpath.basename(posixpath.dirname(dst)), "copying": True})

        async def walk(src, dst):
            dirs.append(dst)
            for name, is_dir, size, mtime in await self._entries(src, src_house):
                if is_dir:
                    await walk(posixpath.join(src, name), posixpath.join(dst, name))
                else:
                    add(posixpath.join(src, name), posixpath.join(dst, name), size, mtime)

        try:
            top = set(await self.house.listdir(dest))
            for src in sources:
                name = posixpath.basename(src)
                if not await src_house.exists(src):
                    raise TransferError(T("err_gone", name=name))
                st = await src_house.stat(src)
                is_dir = st.get("st_ifmt") == "S_IFDIR"
                if same and posixpath.dirname(src) == dest:  # im selben Ordner eingefuegt
                    stem, ext = (name, "") if is_dir else os.path.splitext(name)
                    name, i = f"{stem}{T('copy_suffix')}{ext}", 2
                    while name in top:
                        name, i = f"{stem}{T('copy_suffix')} ({i}){ext}", i + 1
                    top.add(name)
                if is_dir:
                    await walk(src, posixpath.join(dest, name))
                else:
                    add(src, posixpath.join(dest, name), st.get("st_size", 0), st.get("st_mtime"))
        finally:
            if not same:
                await self._close(src_house)
        return {"dirs": dirs, "files": files, "taken": await self._mark_existing(files), "space": await self._space(self.house)}

    async def plan_download(self, remote_paths, local_dir):
        dirs, files = [], []

        async def walk(remote, local):
            dirs.append(local)
            for name, is_dir, size, mtime in await self._entries(remote):
                r, l = posixpath.join(remote, name), os.path.join(local, windows_name(name))
                if is_dir:
                    await walk(r, l)
                else:
                    files.append({"src": r, "dst": l, "size": size, "mtime": mtime, "old": None})

        for r in remote_paths:
            local = os.path.join(local_dir, windows_name(posixpath.basename(r)))
            st = await self.house.stat(r)
            if st.get("st_ifmt") == "S_IFDIR":
                await walk(r, local)
            else:
                files.append({"src": r, "dst": local, "size": st.get("st_size", 0), "mtime": st.get("st_mtime"), "old": None})
        taken = {}
        for f in files:
            parent, name = os.path.split(f["dst"])
            if parent not in taken:
                taken[parent] = {n.casefold() for n in os.listdir(parent)} if os.path.isdir(parent) else set()
            if name.casefold() in taken[parent] and os.path.exists(f["dst"]):
                st = os.stat(f["dst"])
                f["old"] = (st.st_size, datetime.datetime.fromtimestamp(st.st_mtime))
        usage = shutil.disk_usage(local_dir)
        return {"dirs": dirs, "files": files, "taken": taken, "space": (usage.free, usage.total)}

    # --- Uebertragungen ausfuehren --------------------------------------------------
    async def _xfer_house(self, bundle) -> HouseArrestService:
        if self.xhouse is None or self.xbundle != bundle:
            await self.drop_xfer()
            self.xhouse = await self._vend(bundle)
            self.xbundle = bundle
        return self.xhouse

    async def drop_xfer(self):
        house, self.xhouse = self.xhouse, None
        src, self.xsrc = self.xsrc, None
        await self._close(house)
        await self._close(src)

    @contextlib.asynccontextmanager
    async def _source(self, job, house):
        """Liefert (lesen, Groesse): Quelle ist eine Datei auf dem PC oder - beim Kopieren - auf dem Geraet."""
        if job.src_bundle is None:
            with open(job.src, "rb") as f:
                yield (lambda: asyncio.to_thread(f.read, CHUNK)), (lambda: os.path.getsize(job.src))
            return
        if job.src_bundle != job.bundle:
            if self.xsrc is None or self.xsrc_bundle != job.src_bundle:
                old, self.xsrc = self.xsrc, None
                await self._close(old)
                self.xsrc = await self._vend(job.src_bundle)
                self.xsrc_bundle = job.src_bundle
            house = self.xsrc
        size = (await house.stat(job.src)).get("st_size", 0)
        handle = await house.fopen(job.src, "r")

        async def read():
            left = size - job.done
            return await house.fread(handle, min(CHUNK, left)) if left > 0 else b""

        try:
            yield read, lambda: size
        finally:
            await asyncio.wait_for(house.fclose(handle), 5)

    async def make_dirs(self, bundle, dirs):
        house = await self._xfer_house(bundle)
        for d in dirs:
            if not await house.exists(d):
                await house.makedirs(d)

    async def upload_file(self, bundle, job):
        """Erst unter Zwischennamen kopieren, Groesse pruefen, dann in einem Schritt an die Zielstelle umbenennen.

        Bis dahin bleibt eine vorhandene Datei unangetastet.
        """
        house = await self._xfer_house(bundle)
        try:
            await self._upload(house, job)
        except BaseException as e:
            if not isinstance(e, (Cancelled, TransferError, OSError)) or isinstance(e, (ConnectionError, TimeoutError)):
                await self.drop_xfer()  # Verbindung in unklarem Zustand: naechste Datei bekommt eine neue
            raise

    async def _upload(self, house, job):
        dst, tmp = job.dst, job.tmp
        if not job.replace and await house.exists(dst):
            raise TransferError(T("err_dst_exists"))
        parent = posixpath.dirname(dst)
        if not await house.exists(parent):
            await house.makedirs(parent)
        try:
            async with self._source(job, house) as (read, src_size):
                handle = await house.fopen(tmp, "w")
                try:
                    while chunk := await read():
                        if job.cancel.is_set():
                            raise Cancelled()
                        await house.fwrite(handle, chunk)
                        job.done += len(chunk)
                finally:
                    await asyncio.wait_for(house.fclose(handle), 5)
            if job.cancel.is_set():
                raise Cancelled()
            size = (await house.stat(tmp)).get("st_size")
            if size != job.done or size != src_size():
                raise TransferError(T("err_incomplete"))
            if not job.replace and await house.exists(dst):
                raise TransferError(T("err_dst_exists"))
            await house.rename(tmp, dst)
        except BaseException:
            try:
                await asyncio.wait_for(house.rm(tmp), 5)
                job.tmp_removed = True
            except Exception:  # noqa: BLE001  (wird beim naechsten Oeffnen der App nachgeholt)
                pass
            raise
        job.tmp_removed = True

    async def download_file(self, bundle, job):
        house = await self._xfer_house(bundle)
        try:
            await self._download(house, job)
        except BaseException as e:
            if not isinstance(e, (Cancelled, TransferError, OSError)) or isinstance(e, (ConnectionError, TimeoutError)):
                await self.drop_xfer()
            raise

    async def _download(self, house, job):
        os.makedirs(os.path.dirname(job.dst), exist_ok=True)
        size = (await house.stat(job.src)).get("st_size", 0)
        job.size = size
        try:
            with open(job.tmp, "wb") as f:
                handle = await house.fopen(job.src, "r")
                try:
                    while job.done < size:
                        if job.cancel.is_set():
                            raise Cancelled()
                        data = await house.fread(handle, min(CHUNK, size - job.done))
                        if not data:
                            break
                        await asyncio.to_thread(f.write, data)
                        job.done += len(data)
                finally:
                    await asyncio.wait_for(house.fclose(handle), 5)
            if job.cancel.is_set():
                raise Cancelled()
            if job.done != size or os.path.getsize(job.tmp) != size:
                raise TransferError(T("err_incomplete"))
            if not job.replace and os.path.exists(job.dst):
                raise TransferError(T("err_dst_exists"))
            os.replace(job.tmp, job.dst)
        except BaseException:
            try:
                os.remove(job.tmp)
            except OSError:
                pass
            raise


class Job:
    """Eine Datei in der Warteschlange."""

    _next = 0

    def __init__(self, up: bool, bundle: str, src: str, dst: str, size: int, replace: bool, src_bundle: str | None = None):
        Job._next += 1
        self.src_bundle = src_bundle  # gesetzt = Kopie auf dem Geraet
        self.id = f"j{Job._next}"
        self.up, self.bundle, self.src, self.dst, self.size, self.replace = up, bundle, src, dst, size, replace
        tmp = f"{TMP_PREFIX}{uuid.uuid4().hex[:12]}{TMP_SUFFIX}"
        self.tmp = posixpath.join(posixpath.dirname(dst), tmp) if up else os.path.join(os.path.dirname(dst), tmp)
        self.tmp_removed = False
        self.name = posixpath.basename(dst) if up else os.path.basename(dst)
        self.done = 0
        self.state = "wait"  # wait | run | done | error | cancel
        self.error = ""
        self.cancel = threading.Event()


# --- Darstellung -----------------------------------------------------------------
LIGHT = {"bg": "#fafafa", "fg": "#1b1b1b", "dim": "#a0a0a0", "hover": "#e8e8e8", "accent": "#0067c0", "line": "#e0e0e0",
         "side": "#f3f3f3", "muted": "#707070", "sel": "#cce4f7", "track": "#dcdcdc", "ok": "#1a7f37", "bad": "#c42b1c",
         "drop": "#e5f1fb"}
DARK = {"bg": "#1c1c1c", "fg": "#f3f3f3", "dim": "#6b6b6b", "hover": "#2f2f2f", "accent": "#60cdff", "line": "#333333",
        "side": "#202020", "muted": "#9a9a9a", "sel": "#1f4a66", "track": "#3d3d3d", "ok": "#6ccb5f", "bad": "#ff99a4",
        "drop": "#16303f"}
ICON_FONT = "Segoe MDL2 Assets"
ICON_FONT_FILE = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segmdl2.ttf")
ZOOMS = [70, 80, 90, 100, 110, 125, 150, 175, 200]

# Dateiart -> (Symbol, Farbe, Endungen)
FILE_KINDS = {
    "folder": ("\uE8D5", "#e8a93a", ()),
    "video": ("\uE714", "#8a7be0", ("mp4", "mkv", "avi", "mov", "m4v", "webm", "wmv", "mpg", "mpeg", "ts", "flv")),
    "audio": ("\uE8D6", "#d4537e", ("mp3", "m4a", "flac", "wav", "ogg", "opus", "aac", "m4b", "wma")),
    "image": ("\uE8B9", "#1d9e75", ("jpg", "jpeg", "png", "gif", "heic", "webp", "bmp", "tif", "tiff", "svg")),
    "pdf": ("\uEA90", "#d85a30", ("pdf",)),
    "archive": ("\uE7B8", "#ba7517", ("zip", "rar", "7z", "tar", "gz")),
    "text": ("\uE8A5", "#378add", ("txt", "md", "doc", "docx", "pages", "rtf", "srt", "sub", "ass", "epub", "csv", "xlsx", "html")),
    "other": ("\uE7C3", "#8a8a8a", ()),
}
KIND_BY_EXT = {e: k for k, (_g, _c, exts) in FILE_KINDS.items() for e in exts}


def settings_file() -> str:
    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "krodosch_transfer_settings.json")


def system_is_dark() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:  # noqa: BLE001
        return False


def dark_titlebar(win, dark: bool):
    try:
        import ctypes

        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:  # noqa: BLE001
        pass


def flag_image(code: str, h: int) -> Image.Image:
    """Kleine Flagge mit runden Ecken. Emoji-Flaggen zeigt Windows nicht an, deshalb gezeichnet."""
    W, H = 720, 480
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    if code == "de":
        for i, c in enumerate(("#000000", "#dd0000", "#ffce00")):
            d.rectangle([0, i * 160, W, i * 160 + 160], fill=c)
    elif code == "fr":
        for i, c in enumerate(("#0055a4", "#ffffff", "#ef4135")):
            d.rectangle([i * 240, 0, i * 240 + 240, H], fill=c)
    elif code == "es":
        d.rectangle([0, 0, W, H], fill="#aa151b")
        d.rectangle([0, 120, W, 360], fill="#f1bf00")
    elif code == "en":
        d.rectangle([0, 0, W, H], fill="#012169")
        for width, c in ((96, "white"), (36, "#c8102e")):
            d.line([(0, 0), (W, H)], fill=c, width=width)
            d.line([(0, H), (W, 0)], fill=c, width=width)
        for width, c in ((160, "white"), (96, "#c8102e")):
            d.rectangle([(W - width) // 2, 0, (W + width) // 2, H], fill=c)
            d.rectangle([0, (H - width) // 2, W, (H + width) // 2], fill=c)
    else:  # neue Sprache ohne gezeichnete Flagge: Kuerzel
        d.rectangle([0, 0, W, H], fill="#5a6b7b")
        d.text((W // 2, H // 2), code.upper(), font=ImageFont.truetype("seguisb.ttf", 300), fill="white", anchor="mm")
    d.rounded_rectangle([0, 0, W - 1, H - 1], 60, outline="#8a8a8a", width=16)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], 60, fill=255)
    im.putalpha(mask)
    return im.resize((h * 3 // 2, h), Image.LANCZOS)


class ToolButton(tk.Frame):
    """Flache Schaltflaeche im Stil der Explorer-Befehlsleiste.

    kind: "bar" = Symbol neben Text, "big" = Symbol ueber Text, "small" = niedrige Zeile in der grossen Leiste.
    """

    def __init__(self, master, icon, text, command, app, kind="bar"):
        super().__init__(master, cursor="hand2", padx=7, pady={"bar": 6, "big": 5, "small": 1}[kind])
        self.app, self.command, self.enabled, self.hover = app, command, True, False
        self.emph = False  # hervorgehoben, z. B. "Einfuegen", wenn etwas in der Zwischenablage liegt
        self.icon = tk.Label(self, text=icon, font=app.f_bigbtn if kind == "big" else app.f_ui_icon if kind == "small" else app.f_icon)
        self.lbl = tk.Label(self, text=text, font=app.f_ui, justify="center")
        if kind == "big":
            self.icon.pack(side="top", pady=(2, 4))
            self.lbl.pack(side="top")
        else:
            self.icon.pack(side="left")
            if text:
                self.lbl.pack(side="left", padx=(7, 0))
        for w in (self, self.icon, self.lbl):
            w.bind("<Enter>", lambda _e: self._set_hover(True))
            w.bind("<Leave>", lambda _e: self._set_hover(False))
            w.bind("<Button-1>", self._click)

    def _set_hover(self, v):
        self.hover = v
        self.paint()

    def _click(self, _e):
        if self.enabled:
            self.command()

    def set_enabled(self, v: bool):
        if v != self.enabled:
            self.enabled = v
            self.configure(cursor="hand2" if v else "arrow")
            self.paint()

    def set_emph(self, v: bool):
        if v != self.emph:
            self.emph = v
            self.paint()

    def paint(self):
        p = self.app.pal
        bg = p["bg"] if not self.enabled else p["sel"] if self.emph else p["hover"] if self.hover else p["bg"]
        self.configure(bg=bg)
        self.icon.configure(bg=bg, fg=p["accent"] if self.enabled else p["dim"])
        self.lbl.configure(bg=bg, fg=p["fg"] if self.enabled else p["dim"])


def work_area(x: int, y: int):
    """Nutzbare Flaeche des Bildschirms an dieser Stelle: links, oben, rechts, unten."""
    import ctypes
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("mon", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    info = Info(size=ctypes.sizeof(Info))
    user = ctypes.windll.user32
    user.MonitorFromPoint.restype = wintypes.HANDLE
    user.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    user.GetMonitorInfoW(user.MonitorFromPoint(wintypes.POINT(x, y), 2), ctypes.byref(info))
    return info.work.left, info.work.top, info.work.right, info.work.bottom


class PopupMenu(tk.Toplevel):
    """Menue im Design der App: verfuegbare Eintraege kraeftig mit farbigem Symbol, gesperrte deutlich blass.

    items: None = Trennlinie, str = Ueberschrift, sonst dict(text, icon, key, cmd, on, emph)
    """

    def __init__(self, app, items, x: int, y: int, right_edge: int | None = None):
        super().__init__(app)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.app, self.rows, self.cur = app, [], None
        self.back = app.focus_get()
        p = app.pal
        self.configure(bg=p["bg"], highlightthickness=1, highlightbackground=p["dim"], highlightcolor=p["dim"])
        box = tk.Frame(self, bg=p["bg"], padx=4, pady=4)
        box.pack()
        for it in items:
            if it is None:
                tk.Frame(box, height=1, bg=p["line"]).pack(fill="x", padx=8, pady=4)
                continue
            if isinstance(it, str):
                tk.Label(box, text=it, font=app.f_ui, bg=p["bg"], fg=p["muted"], anchor="w").pack(fill="x", padx=10, pady=(4, 2))
                continue
            on = it.get("on", True)
            row = tk.Frame(box, bg=p["bg"], padx=8, pady=5, cursor="hand2" if on else "arrow")
            row.pack(fill="x")
            emph = on and it.get("emph")
            if it.get("img"):
                icon = tk.Label(row, image=it["img"])
            else:
                icon = tk.Label(row, text=it.get("icon", ""), font=app.f_icon, width=2, fg=p["accent"] if on else p["dim"])
            text = tk.Label(row, text=it["text"], font=app.f_ui_semi if emph else app.f_ui, anchor="w", fg=p["fg"] if on else p["dim"])
            key = tk.Label(row, text=it.get("key", ""), font=app.f_ui, anchor="e", fg=p["muted"] if on else p["dim"])
            icon.pack(side="left")
            text.pack(side="left", padx=(8, 28))
            key.pack(side="right")
            r = {"w": (row, icon, text, key), "on": on, "emph": emph, "cmd": it.get("cmd"), "text": it["text"]}
            self.rows.append(r)
            for w in r["w"]:
                w.bind("<Enter>", lambda _e, r=r: self.highlight(r))
                w.bind("<ButtonRelease-1>", lambda _e, r=r: self.choose(r))
            self._paint(r)
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        left, top, right, bottom = work_area(x, y)
        if right_edge is not None:  # rechtsbuendig ausrichten
            x = max(left, right_edge - w)
        x = x if x + w <= right else max(left, x - w)
        y = y if y + h <= bottom else max(top, y - h)
        self.geometry(f"+{x}+{y}")
        self._round()
        self.deiconify()
        self.lift()
        self.grab_set()
        self.focus_force()
        self.bind("<Button>", self._outside)
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Down>", lambda _e: self._step(1))
        self.bind("<Up>", lambda _e: self._step(-1))
        self.bind("<Return>", lambda _e: self.cur and self.choose(self.cur))
        self._timer = self.after(150, self._watch_focus)

    def _round(self):
        try:  # abgerundete Ecken unter Windows 11
            import ctypes

            val = ctypes.c_int(3)
            for hwnd in (self.winfo_id(), ctypes.windll.user32.GetParent(self.winfo_id())):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:  # noqa: BLE001
            pass

    def _paint(self, r):
        p = self.app.pal
        bg = p["bg"] if not r["on"] else p["hover"] if r is self.cur and not r["emph"] else p["sel"] if r["emph"] else p["bg"]
        if r["emph"] and r is self.cur:
            bg = p["track"]
        for w in r["w"]:
            w.configure(bg=bg)

    def highlight(self, r):
        old, self.cur = self.cur, r if r and r["on"] else None
        for x in (old, self.cur):
            if x:
                self._paint(x)

    def _step(self, d: int):
        on = [r for r in self.rows if r["on"]]
        if on:
            i = on.index(self.cur) + d if self.cur in on else (0 if d > 0 else -1)
            self.highlight(on[i % len(on)])

    def choose(self, r):
        if r["on"]:
            self.close()
            self.app.after(1, r["cmd"])

    def _inside(self, x, y):
        return (self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width()
                and self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height())

    def _outside(self, e):
        if self._inside(e.x_root, e.y_root):
            return
        self.close()
        tree = self.app.tree
        if e.num == 3 and self.app.winfo_containing(e.x_root, e.y_root) is tree:  # gleich das naechste Menue zeigen
            x, y = e.x_root, e.y_root
            tree.event_generate("<Button-3>", x=x - tree.winfo_rootx(), y=y - tree.winfo_rooty(), rootx=x, rooty=y)

    def _watch_focus(self):
        self._timer = None

        def out(_e):
            if self._timer is None:
                self._timer = self.after(20, self._lost_focus)

        self.bind("<FocusOut>", out)

    def _lost_focus(self):
        self._timer = None
        if self.winfo_exists() and self.focus_displayof() is None:
            self.close()

    def close(self):
        if self.winfo_exists():
            if self._timer:  # sonst ruft Tk spaeter einen inzwischen neu vergebenen Befehlsnamen auf
                self.after_cancel(self._timer)
            self.grab_release()
            self.destroy()
            if self.app.popup is self:
                self.app.popup = None
            with contextlib.suppress(Exception):  # Element kann inzwischen weg sein
                self.back.focus_set()


class Dialog(tk.Toplevel):
    """Modaler Dialog im Design der App. result bleibt None, wenn abgebrochen wird."""

    def __init__(self, app, title: str):
        super().__init__(app)
        self.withdraw()
        self.app, self.result = app, None
        self.title(title)
        self.resizable(False, False)
        self.transient(app)
        self.configure(bg=app.pal["bg"])
        self.body = tk.Frame(self, bg=app.pal["bg"], padx=22, pady=18)
        self.body.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda _e: self.destroy())

    def label(self, parent, text, font=None, color="fg", **kw):
        return tk.Label(parent, text=text, font=font or self.app.f_ui, bg=parent["bg"], fg=self.app.pal[color], justify="left", **kw)

    def close(self, result):
        self.result = result
        self.destroy()

    def run(self, focus=None):
        self.update_idletasks()
        a = self.app
        x = a.winfo_rootx() + (a.winfo_width() - self.winfo_reqwidth()) // 2
        y = a.winfo_rooty() + (a.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        dark_titlebar(self, a.pal is DARK)
        self.deiconify()
        self.grab_set()
        (focus or self).focus_set()
        self.wait_window()
        return self.result


class NameDialog(Dialog):
    def __init__(self, app, title, button, initial=""):
        super().__init__(app, title)
        self.label(self.body, T("name")).pack(anchor="w")
        self.entry = ttk.Entry(self.body, width=52, font=app.f_list)
        self.entry.insert(0, initial)
        self.entry.selection_range(0, len(os.path.splitext(initial)[0]) if initial else "end")
        self.entry.pack(fill="x", pady=(6, 4))
        self.hint = self.label(self.body, "", color="bad")
        self.hint.pack(anchor="w")
        row = tk.Frame(self.body, bg=app.pal["bg"])
        row.pack(anchor="e", pady=(8, 0))
        ttk.Button(row, text=T("cancel"), command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(row, text=button, style="Accent.TButton", command=self.accept).pack(side="left")
        self.entry.bind("<Return>", lambda _e: self.accept())

    def accept(self):
        name = self.entry.get().strip()
        if not name or name in (".", "..") or "/" in name or "\\" in name:
            self.hint.configure(text=T("name_invalid"))
            return
        self.close(name)


class ConflictDialog(Dialog):
    """result = ("skip" | "both" | "replace", fuer_alle)"""

    def __init__(self, app, f, up: bool, remaining: int, move_to: str | None = None):
        there, here = (DEV, "PC") if up else ("PC", DEV)
        titles, head = (T("cf_there", where=there), T("cf_new", where=here)), T("cf_head", where=there)
        folder, old_folder = f.get("is_dir", False), f.get("old_dir", False)
        if move_to is not None:
            titles = (T("cf_target"), T("cf_copying" if f.get("copying") else "cf_moving"))
            move_to = T("documents") if posixpath.dirname(f["dst"]) == ROOT_DIR else move_to
            head = T("cf_taken", folder=app.elide(move_to, app.px(260)))
        super().__init__(app, T("cf_title_name" if move_to is not None else "cf_title_file"))
        self.label(self.body, head, font=app.f_big).pack(anchor="w")
        name = posixpath.basename(f["dst"]) if up else os.path.basename(f["dst"])
        self.label(self.body, app.elide(name, app.px(460)), font=app.f_list, color="muted").pack(anchor="w", pady=(2, 12))
        cards = tk.Frame(self.body, bg=app.pal["bg"])
        cards.pack(fill="x")
        for i, (title, size, mtime) in enumerate(((titles[0], *f["old"]), (titles[1], f["size"], f["mtime"]))):
            card = tk.Frame(cards, bg=app.pal["hover"], padx=14, pady=10)
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 6) if i == 0 else (6, 0))
            cards.columnconfigure(i, weight=1, uniform="c", minsize=app.px(220))
            self.label(card, title, font=app.f_list_semi).pack(anchor="w")
            self.label(card, T("folder") if (old_folder, folder)[i] else fmt_size(size)).pack(anchor="w", pady=(4, 0))
            self.label(card, fmt_date(mtime)).pack(anchor="w")
        self.all = tk.BooleanVar(self, False)
        if remaining:
            ttk.Checkbutton(self.body, text=T("cf_all", count=remaining), variable=self.all).pack(anchor="w", pady=(12, 0))
        row = tk.Frame(self.body, bg=app.pal["bg"])
        row.pack(anchor="e", pady=(16, 0))
        choices = [("skip", T("skip")), ("both", T("both")), ("replace", T("replace"))]
        if folder or old_folder:  # Ordner werden nie ersetzt, sonst ginge ihr ganzer Inhalt verloren
            choices.pop()
        for key, text in choices:
            ttk.Button(row, text=text, style="Accent.TButton" if key == "replace" else "TButton",
                       command=lambda k=key: self.close((k, self.all.get()))).pack(side="left", padx=(8, 0))


class App(BaseTk):
    SEP = "__sep__"
    COLS = {"#0": "col_name", "mtime": "col_date", "kind": "col_kind", "size": "col_size"}

    def __init__(self):
        super().__init__()
        self.title(f"{APP_TITLE} – {APP_SUBTITLE}")
        self.geometry("1200x720")
        self.minsize(960, 500)
        try:  # Fenster-/Taskleisten-Icon (auch in der gebauten Exe)
            base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            self.iconphoto(True, tk.PhotoImage(file=os.path.join(base, "icon.png")))
        except Exception:  # noqa: BLE001
            pass
        self.settings = {"theme": "auto", "zoom": 100}
        try:
            with open(settings_file(), encoding="utf-8") as f:
                self.settings.update(json.load(f))
        except Exception:  # noqa: BLE001
            pass
        if self.settings.get("zoom_base") != 2:  # Basisgroessen wurden neu definiert (alter 80 % = neuer 100 %)
            self.settings["zoom"], self.settings["zoom_base"] = 100, 2
        self.zoom = self.settings["zoom"] if self.settings["zoom"] in ZOOMS else 100
        self.pal = LIGHT
        self._overlay: tuple | None = None
        self._space = None
        self._dnd_ready = False
        self._titlebar_dark: bool | None = None
        global LANG
        if self.settings.get("lang") in LANGUAGES:  # sonst gilt die Sprache von Windows
            LANG = self.settings["lang"]

        def font(size, family="Segoe UI", **kw):
            f = tkfont.Font(family=family, size=size, **kw)
            self._fonts.append((f, size))
            return f

        self._fonts: list = []
        self.f_ui, self.f_crumb, self.f_list = font(9), font(10), font(10)
        self.f_list_semi = font(10, "Segoe UI Semibold")
        self.f_title = font(7, weight="bold")
        self.f_icon = font(11, ICON_FONT)
        self.f_head, self.f_big = font(18, weight="bold"), font(11, weight="bold")
        self.f_bigicon = font(48, ICON_FONT)
        self.f_ui_semi = font(9, "Segoe UI Semibold")
        self.f_bigbtn, self.f_ui_icon = font(17, ICON_FONT), font(9, ICON_FONT)

        self.be = Backend()
        # Geraete-Zustand: searching | connecting | connected | lost | error
        self.state = "searching"
        self.serial: str | None = None
        self.device_name = ""  # leer = nicht verbunden
        self._gen = 0  # steigt bei jedem Verbinden/Trennen; aeltere Rueckrufe werden verworfen
        self._polling = False
        self._seen: set = set()
        self._last_attempt = 0.0
        # Ansicht
        self.apps: list[tuple[str, str]] = []
        self.bundle: str | None = None
        self.cwd = ROOT_DIR
        self.history: list[str] = []
        self.busy = False
        self.rows: dict[str, tuple] = {}
        self._elide_job = None
        self._char_w: dict[str, int] = {}
        self._refresh_job = None
        # Icons
        self.icon_src: dict[str, Image.Image] = {}
        self.icon_img: dict[str, ImageTk.PhotoImage] = {}
        self._icon_serial: str | None = None
        self._icons_pending = False
        # Uebertragungen
        self.jobs: list[Job] = []
        self.running: Job | None = None
        self._intake: list = []
        self._intake_active = False
        self._samples: deque = deque()
        self._hide_job = None
        self._closing = False
        self._drop_hide = None
        # Verschieben auf dem Geraet
        self._press: tuple | None = None  # (x, y, Zeile, war schon markiert)
        self._drag: dict | None = None
        self.clip: list[str] = []  # ausgeschnittene Pfade (gehoeren zu clip_bundle)
        self.clip_bundle: str | None = None
        self.clip_cut = True  # False = kopieren
        self.popup: PopupMenu | None = None

        self._resize_fonts()
        self.rebuild_images()
        self._build()
        self.apply_theme()
        self._apply_zoom_layout()
        for seq in ("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"):
            self.bind_all(seq, lambda _e: self.step_zoom(1))
        for seq in ("<Control-minus>", "<Control-KP_Subtract>"):
            self.bind_all(seq, lambda _e: self.step_zoom(-1))
        self.bind_all("<Control-0>", lambda _e: self.step_zoom(0))
        self.bind_all("<Control-MouseWheel>", lambda e: self.step_zoom(1 if e.delta > 0 else -1))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._pump()
        self._collect()
        self.connect()
        self.after(1500, self.poll_devices)

    def _pump(self):
        """Rueckrufe aus dem Hintergrund-Thread im UI-Thread ausfuehren."""
        self.after(25, self._pump)  # zuerst neu planen: ein Rueckruf darf einen Dialog oeffnen
        for _ in range(200):
            try:
                fn = self.be.ui.get_nowait()
            except queue.Empty:
                return
            fn()

    def _collect(self):
        """Tk-Objekte duerfen nur im UI-Thread freigegeben werden, deshalb hier statt automatisch aufraeumen."""
        gc.disable()
        gc.collect()
        self.after(10000, self._collect)

    def op(self, coro_fn, ok=None, err=None, lane="browse"):
        """Geraetezugriff starten; Ergebnisse eines inzwischen getrennten Geraets werden ignoriert."""
        gen = self._gen

        def guard(fn):
            return lambda r: fn(r) if fn and gen == self._gen else None

        self.be.submit(coro_fn, guard(ok), guard(err or self.fail), lane)

    def save_settings(self):
        try:
            with open(settings_file(), "w", encoding="utf-8") as f:
                json.dump(self.settings, f)
        except Exception:  # noqa: BLE001
            pass

    # --- Zoom ----------------------------------------------------------------
    def px(self, n: int) -> int:
        """Pixelmass bei 100 % Zoom und 96 dpi -> aktuelle Pixel."""
        return round(n * self.zoom / 100 * self.winfo_fpixels("1i") / 96)

    def _resize_fonts(self):
        for f, base in self._fonts:
            f.configure(size=max(6, round(base * self.zoom / 100)))
        self._char_w.clear()

    def _style(self):
        """Muss nach jedem Theme-Wechsel neu gesetzt werden."""
        style, p = ttk.Style(), self.pal
        row = self.f_list.metrics("linespace") + 14
        style.configure("Treeview", font=self.f_list, rowheight=row)
        style.configure("Side.Treeview", font=self.f_list, rowheight=row + 2)
        style.configure("Xfer.Treeview", font=self.f_ui, rowheight=self.f_ui.metrics("linespace") + 12)
        style.configure("Treeview.Heading", font=self.f_ui)
        for name in ("Files", "Side", "Xfer"):  # ohne den ungenutzten Aufklapp-Pfeil
            style.layout(f"{name}.Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [
                ("Treeitem.image", {"side": "left", "sticky": ""}), ("Treeitem.text", {"side": "left", "sticky": ""})]})])
        style.configure("Files.Treeview", font=self.f_list, rowheight=row)
        for name in ("Files.Treeview", "Side.Treeview"):
            style.map(name, background=[("selected", p["sel"])], foreground=[("selected", p["fg"])])
        style.map("Xfer.Treeview", background=[("selected", p["bg"])], foreground=[("selected", p["fg"])])
        style.configure("Big.Accent.TButton", font=self.f_big, padding=(30, 12))
        for b in ("TButton", "Accent.TButton", "TCheckbutton"):
            style.configure(b, font=self.f_ui)

    def _apply_zoom_layout(self):
        self._style()
        m = self.f_list.measure
        for col, sample in (
            ("mtime", fmt_date(datetime.datetime(2028, 9, 28, 20, 58))),
            ("kind", max(T("kind_folder"), T("kind_ext", ext="WEBM"), key=m)),
            ("size", fmt_size(1023.9 * 1024**2)),
        ):
            w = max(m(sample), self.f_ui.measure(T(self.COLS[col]) + "  ▼")) + 26
            self.tree.column(col, width=w, minwidth=w)
        self.side_frame.configure(width=self.px(210))
        self.xtree.column("state", width=self.f_ui.measure(T("job_run", done="9999,9 MB", size="9999,9 MB")) + 30)
        self.xtree.column("x", width=self.px(36))
        self.rebuild_images()
        self.populate_apps()
        self.fill_tree()
        self.render_jobs()
        self.zoom_lbl.configure(text=f"{self.zoom} %")
        self.b_zout.set_enabled(self.zoom > ZOOMS[0])
        self.b_zin.set_enabled(self.zoom < ZOOMS[-1])
        self.show_ribbon()
        self.fit_width()

    def step_zoom(self, direction: int):
        new = 100 if direction == 0 else ZOOMS[max(0, min(len(ZOOMS) - 1, ZOOMS.index(self.zoom) + direction))]
        if new == self.zoom:
            return
        self.zoom = self.settings["zoom"] = new
        self.save_settings()
        self._resize_fonts()
        self._apply_zoom_layout()
        self.update_nav()

    # --- Theme -----------------------------------------------------------
    def apply_theme(self):
        mode = self.settings.get("theme", "auto")
        dark = system_is_dark() if mode == "auto" else mode == "dark"
        sv_ttk.set_theme("dark" if dark else "light")
        p = self.pal = DARK if dark else LIGHT
        self._style()
        self.configure(bg=p["bg"])
        for w in self._frames:
            w.configure(bg=p["bg"])
        for w in self._lines:
            w.configure(bg=p["line"])
        for w in (self.side_frame, self.space_box):
            w.configure(bg=p["side"])
        self.side_title.configure(bg=p["side"], fg=p["muted"])
        self.space_lbl.configure(bg=p["side"], fg=p["muted"])
        for lbl, color in self._labels:
            lbl.configure(bg=p["bg"], fg=p[color])
        self.tree.tag_configure("cut", foreground=p["dim"])
        self.tree.tag_configure("drop", background=p["accent"], foreground=p["bg"])
        self.drop_lbl.configure(bg=p["drop"], fg=p["accent"], highlightbackground=p["accent"])
        for b in self._toolbuttons:
            b.paint()
        self.apps_tree.tag_configure("main", font=self.f_list_semi)
        self.apps_tree.tag_configure("dim", font=self.f_list, foreground=p["muted"])
        self.apps_tree.tag_configure("sep", font=self.f_ui, foreground=p["muted"])
        for tag, color in (("wait", "muted"), ("done", "ok"), ("error", "bad"), ("cancel", "muted"), ("run", "fg")):
            self.xtree.tag_configure(tag, foreground=p[color])
        self.rebuild_images()
        self.populate_apps()  # die Listen verweisen noch auf die alten Bilder
        self.fill_tree()
        self.render_jobs()
        self.update_nav()
        if dark != self._titlebar_dark:
            self._titlebar_dark = dark
            dark_titlebar(self, dark)
            self.withdraw()  # Titelleiste neu zeichnen lassen
            self.deiconify()

    def set_theme(self, mode: str):
        self.settings["theme"] = mode
        self.save_settings()
        self.apply_theme()

    def set_language(self, code: str):
        """Oberflaeche in der neuen Sprache neu aufbauen; Verbindung und Uebertragungen laufen weiter."""
        global LANG
        self.settings["lang"] = code
        self.save_settings()
        if code == LANG:
            return
        LANG = code
        needle, sel, top = self.search_var.get(), self.tree.selection(), self.tree.yview()[0]
        self.end_drag()
        for name in ("_elide_job", "_drop_hide"):
            if getattr(self, name):
                self.after_cancel(getattr(self, name))
                setattr(self, name, None)
        for w in self.winfo_children():
            w.destroy()
        self._crumb_state = None
        self._build()
        self.search_var.set(needle)
        self.apply_theme()
        self._apply_zoom_layout()
        self.show_space(self._space)
        if self._overlay:
            self.show_overlay(*self._overlay)
        self.tree.selection_set([n for n in sel if self.tree.exists(n)])
        self.tree.yview_moveto(top)
        self.tree.focus_set()
        if self.bundle:
            self.update_status()
        else:
            self.say(T("connecting") if self.state == "connecting" else T("no_apps") if self.state == "connected" else T("not_connected"))

    # --- UI ------------------------------------------------------------------
    def _build(self):
        self._frames: list = []
        self._lines: list = []
        self._labels: list = []
        self._toolbuttons: list[ToolButton] = []

        def frame(parent, **kw):
            f = tk.Frame(parent, **kw)
            self._frames.append(f)
            return f

        def line(parent, vertical=False):
            f = tk.Frame(parent, width=1 if vertical else 0, height=0 if vertical else 1)
            self._lines.append(f)
            return f

        def label(parent, text="", color="fg", font=None, **kw):
            lbl = tk.Label(parent, text=text, font=font or self.f_ui, **kw)
            self._labels.append((lbl, color))
            return lbl

        def tool(parent, icon, text, cmd, kind="bar"):
            b = ToolButton(parent, icon, text, cmd, self, kind)
            self._toolbuttons.append(b)
            return b

        # Befehlsleiste
        bar = self._bar = frame(self, padx=6, pady=4)
        bar.pack(fill="x")
        corner = frame(bar)
        corner.pack(side="right", anchor="n")
        self.b_set = tool(corner, "\uE713", "", self.open_settings)
        self.b_fold = tool(corner, "\uE70E", "", self.toggle_ribbon)
        # Sprache: Flagge und Name in der jeweiligen Sprache, damit man sie immer wiederfindet
        self.b_lang = tool(corner, "", f"{LANGUAGES[LANG]}  ▾", self.open_languages)
        self.b_set.grid(row=0, column=2, padx=1)
        self.b_fold.grid(row=0, column=1, padx=1)

        # schmale Fassung
        slim = self.slim = frame(bar)
        self.b_add = tool(slim, "\uE898", T("add_to") + "  ▾", self.open_add_menu)
        self.b_down = tool(slim, "\uE896", T("save_pc"), self.download_selected)
        self.b_mkdir = tool(slim, "\uE8F4", T("new_folder"), self.new_folder)
        self.b_ren = tool(slim, "\uE8AC", T("rename"), self.rename_selected)
        self.b_del = tool(slim, "\uE74D", T("delete"), self.delete_selected)
        self.b_add.pack(side="left", padx=1)
        self.b_down.pack(side="left", padx=1)
        line(slim, True).pack(side="left", fill="y", padx=8, pady=6)
        for b in (self.b_mkdir, self.b_ren, self.b_del):
            b.pack(side="left", padx=1)
        line(slim, True).pack(side="left", fill="y", padx=8, pady=6)
        self.b_cut = tool(slim, "\uE8C6", "", self.cut_selected)
        self.b_copy = tool(slim, "\uE8C8", "", self.copy_selected)
        self.b_paste = tool(slim, "\uE77F", "", self.paste)
        for b in (self.b_cut, self.b_copy, self.b_paste):
            b.pack(side="left", padx=1)

        # ausgeklappte Fassung mit Gruppen wie im Explorer
        rib = self.ribbon = frame(bar)

        def group(title, last=False):
            g = frame(rib)
            g.pack(side="left", fill="y")
            label(g, title, color="muted", font=self.f_ui).pack(side="bottom", pady=(2, 0))
            inner = frame(g)
            inner.pack(side="top", fill="both", expand=True)
            if not last:
                line(rib, True).pack(side="left", fill="y", padx=6, pady=4)
            return inner

        def big(g, icon, text, cmd):
            b = tool(g, icon, text, cmd, "big")
            b.pack(side="left", fill="y", padx=1)
            return b

        g = group(T("g_clip"))
        self.r_paste = big(g, "\uE77F", T("r_paste"), self.paste)
        self.r_cut = big(g, "\uE8C6", T("r_cut"), self.cut_selected)
        self.r_copy = big(g, "\uE8C8", T("r_copy"), self.copy_selected)
        g = group(T("g_transfer"))
        self.r_files = big(g, "\uE898", T("r_files"), self.add_files)
        self.r_folder = big(g, "\uE8F4", T("r_folder"), self.add_folder)
        self.r_down = big(g, "\uE896", T("r_save"), self.download_selected)
        g = group(T("g_organize"))
        self.r_mkdir = big(g, "\uE710", T("r_new"), self.new_folder)
        self.r_ren = big(g, "\uE8AC", T("r_rename"), self.rename_selected)
        self.r_del = big(g, "\uE74D", T("r_delete"), self.delete_selected)
        g = group(T("g_select"), last=True)
        self.r_all = tool(g, "\uE8B3", T("sel_all"), self.select_all, "small")
        self.r_none = tool(g, "\uE8E6", T("sel_none"), lambda: self.tree.selection_set([]), "small")
        self.r_inv = tool(g, "\uE8AB", T("sel_invert"), lambda: self.tree.selection_toggle(self.tree.get_children()), "small")
        for b in (self.r_all, self.r_none, self.r_inv):
            b.pack(side="top", fill="x")
        self.show_ribbon()
        line(self).pack(fill="x")

        # Adressleiste
        addr = frame(self, padx=8, pady=6)
        addr.pack(fill="x")
        self.b_back = tool(addr, "\uE72B", "", self.go_back)
        self.b_up = tool(addr, "\uE74A", "", self.go_up)
        self.b_back.pack(side="left")
        self.b_up.pack(side="left")
        self.search_var = tk.StringVar(self)
        self.b_clear = tool(addr, "\uE711", "", self.clear_search)
        self.search = ttk.Entry(addr, textvariable=self.search_var, width=26, font=self.f_ui)
        self.search.pack(side="right", padx=(4, 4))
        label(addr, "\uE721", color="muted", font=self.f_icon).pack(side="right")
        self.search_var.trace_add("write", lambda *_a: self.on_search())
        self.search.bind("<Escape>", lambda _e: (self.clear_search(), self.tree.focus_set()))
        self.crumbs = frame(addr)
        self.crumbs.pack(side="left", fill="x", expand=True, padx=(8, 0))
        line(self).pack(fill="x")

        # Statusleiste (vor dem Hauptbereich gepackt, damit sie nie verdraengt wird)
        st = frame(self, padx=12, pady=4)
        st.pack(side="bottom", fill="x")
        line(self).pack(side="bottom", fill="x")
        self.status = label(st, anchor="w")
        self.status.pack(side="left")
        self.b_zin = tool(st, "\uE8A3", "", lambda: self.step_zoom(1))
        self.b_zin.pack(side="right")
        self.zoom_lbl = label(st, "100 %", width=6)
        self.zoom_lbl.pack(side="right")
        self.b_zout = tool(st, "\uE71F", "", lambda: self.step_zoom(-1))
        self.b_zout.pack(side="right")

        # Uebertragungen (nur sichtbar, wenn es welche gibt)
        self.xpanel = frame(self)
        line(self.xpanel).pack(fill="x")
        head = frame(self.xpanel, padx=12, pady=6)
        head.pack(fill="x")
        self.xhead = label(head, font=self.f_list_semi)
        self.xhead.pack(side="left")
        self.xinfo = label(head, color="muted")
        self.xinfo.pack(side="left", padx=12)
        self.xbtn = ttk.Button(head, text=T("cancel_all"), command=self.xfer_button)
        self.xbtn.pack(side="right")
        self.xbar = ttk.Progressbar(head, maximum=1000, length=200)
        self.xbar.pack(side="right", padx=12)
        self.xlist = frame(self.xpanel)
        self.xtree = ttk.Treeview(self.xlist, columns=("state", "x"), show="tree", selectmode="none", height=4, style="Xfer.Treeview")
        self.xtree.column("#0", stretch=True)
        self.xtree.column("state", anchor="e", stretch=False)
        self.xtree.column("x", anchor="center", stretch=False)
        xsb = ttk.Scrollbar(self.xlist, orient="vertical", command=self.xtree.yview)
        self.xtree.configure(yscrollcommand=xsb.set)
        xsb.pack(side="right", fill="y")
        self.xtree.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.xtree.bind("<Button-1>", self.on_xfer_click)

        # Hauptbereich
        main = self.main_area = frame(self)
        main.pack(fill="both", expand=True)
        self.side_frame = tk.Frame(main, width=260)
        self.side_frame.pack(side="left", fill="y")
        self.side_frame.pack_propagate(False)
        self.side_title = tk.Label(self.side_frame, text=T("apps_title"), font=self.f_title, anchor="w")
        self.side_title.pack(fill="x", padx=14, pady=(12, 4))
        self.space_box = tk.Frame(self.side_frame)
        self.space_box.pack(side="bottom", fill="x", padx=14, pady=(4, 12))
        self.space_lbl = tk.Label(self.space_box, font=self.f_ui, anchor="w")
        self.space_bar = ttk.Progressbar(self.space_box, maximum=1000)
        t = self.apps_tree = ttk.Treeview(self.side_frame, show="tree", selectmode="extended", style="Side.Treeview")
        self._app_mod = False
        t.bind("<Button-1>", self.on_apps_click)
        t.bind("<Key>", lambda _e: setattr(self, "_app_mod", False), add="+")
        t.bind("<Control-a>", self.apps_select_all)
        t.bind("<Return>", self.open_selected_app)
        t.bind("<Double-1>", self.open_selected_app)
        t.bind("<<TreeviewSelect>>", self.on_app_selected)
        t.bind("<Button-3>", self.on_apps_context)
        t.pack(fill="both", expand=True, padx=(6, 0), pady=(0, 6))
        line(main, True).pack(side="left", fill="y")

        right = frame(main)
        right.pack(side="left", fill="both", expand=True)
        t = self.tree = ttk.Treeview(right, columns=("mtime", "kind", "size"), selectmode="extended", style="Files.Treeview")
        for col in self.COLS:
            t.heading(col, anchor="e" if col == "size" else "w", command=lambda c=col: self.sort_by(c))
            t.column(col, anchor="e" if col == "size" else "w", stretch=col == "#0")
        t.column("#0", width=380, minwidth=160)
        sb = ttk.Scrollbar(right, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.bind("<Double-1>", self.on_double)
        t.bind("<Return>", self.on_double)
        t.bind("<Delete>", lambda _e: self.delete_selected())
        t.bind("<F2>", lambda _e: self.rename_selected())
        t.bind("<BackSpace>", lambda _e: self.go_up())
        t.bind("<Control-a>", lambda _e: (self.select_all(), "break")[1])
        t.bind("<<TreeviewSelect>>", lambda _e: self.on_selection())
        t.bind("<Button-3>", self.on_context)
        t.bind("<Configure>", lambda _e: self.schedule_elide())
        t.bind("<Button-1>", self.on_press)
        t.bind("<B1-Motion>", self.on_drag_motion)
        t.bind("<ButtonRelease-1>", self.on_release)
        for key, fn in (("x", self.cut_selected), ("c", self.copy_selected), ("v", self.paste)):
            for k in (key, key.upper()):  # auch bei aktiver Feststelltaste
                t.bind(f"<Control-{k}>", lambda _e, fn=fn: (fn(), "break")[1])
        self.empty_lbl = label(t, color="muted", font=self.f_crumb)
        self.bind("<Escape>", self.on_escape)
        self.bind("<Control-F1>", lambda _e: self.toggle_ribbon())
        self.bind("<F5>", lambda _e: self.reload())
        self.bind("<Control-f>", lambda _e: (self.search.focus_set(), self.search.selection_range(0, "end")))
        self.bind("<Alt-Left>", lambda _e: self.go_back())
        self.bind("<Alt-Up>", lambda _e: self.go_up())

        # Hinweis-Ebene ueber dem Hauptbereich (kein Geraet / getrennt / Fehler)
        self.overlay = frame(main)
        box = frame(self.overlay)
        box.place(relx=0.5, rely=0.46, anchor="center")
        label(box, "\uE88E", color="accent", font=self.f_bigicon).pack()
        self.ov_title = label(box, font=self.f_head)
        self.ov_title.pack(pady=(14, 6))
        self.ov_text = label(box, color="muted", font=self.f_crumb, wraplength=620, justify="center")
        self.ov_text.pack()
        self.ov_btn = ttk.Button(box, text=T("retry"), style="Big.Accent.TButton", command=self.reconnect)

        # Ablageflaeche beim Hineinziehen
        self.drop_lbl = tk.Label(right, font=self.f_big, highlightthickness=2)
        if HAVE_DND:
            # OLE meldet je nach Position eines der Fenster; alle drei verhalten sich gleich
            for w in (self, self.tree, self.drop_lbl):
                if w is not self or not self._dnd_ready:
                    w.drop_target_register(DND_FILES)
                w.dnd_bind("<<DropEnter>>", self.on_drag_enter)
                w.dnd_bind("<<DropPosition>>", self.on_drag_enter)
                w.dnd_bind("<<DropLeave>>", self.on_drag_leave)
                w.dnd_bind("<<Drop>>", self.on_drop)
            self._dnd_ready = True

    # --- Leiste und Menues ------------------------------------------------------------
    def show_ribbon(self):
        room = self.winfo_screenwidth() - self.px(90)
        extra = (self.b_mkdir, self.b_ren, self.b_del)
        for b in extra:
            b.lbl.pack(side="left", padx=(7, 0))
        self.update_idletasks()
        if self.slim.winfo_reqwidth() > room:  # sehr grosser Zoom: hier nur die Symbole zeigen
            for b in extra:
                b.lbl.pack_forget()
        fits = self.ribbon.winfo_reqwidth() <= room
        opened = self.settings.get("ribbon", True) and fits  # bei sehr grossem Zoom bleibt nur die schmale Leiste
        (self.slim if opened else self.ribbon).pack_forget()
        (self.ribbon if opened else self.slim).pack(side="left", fill="y")
        self.b_fold.icon.configure(text="\uE70E" if opened else "\uE70D")
        # ausgeklappt steht der Sprachname dabei, eingeklappt nur die Flagge
        self.b_lang.lbl.configure(text=f"{LANGUAGES[LANG]}  ▾" if opened else "▾")
        self.b_lang.grid_forget()
        self.b_lang.grid(**(dict(row=1, column=0, columnspan=3, sticky="e", pady=(6, 0)) if opened else dict(row=0, column=0, padx=1)))

    def toggle_ribbon(self):
        self.settings["ribbon"] = not self.settings.get("ribbon", True)
        self.save_settings()
        self.show_ribbon()
        self.fit_width()

    def fit_width(self):
        """Mindestbreite so setzen, dass die Leiste nie abgeschnitten wird."""
        self.update_idletasks()
        need = max(960, self._bar.winfo_reqwidth() + 20)
        self.minsize(need, 500)
        if self.winfo_width() < need:
            self.geometry(f"{need}x{self.winfo_height()}")

    def show_menu(self, items, x: int, y: int, right_edge: int | None = None):
        if self.popup:
            self.popup.close()
        self.popup = PopupMenu(self, items, x, y, right_edge)

    def menu_below(self, items, button, right=False):
        x = button.winfo_rootx()
        self.show_menu(items, x, button.winfo_rooty() + button.winfo_height(), x + button.winfo_width() if right else None)

    def open_add_menu(self):
        self.menu_below([dict(text=T("files_dots"), icon="\uE8A5", cmd=self.add_files),
                         dict(text=T("folder_dots"), icon="\uE8B7", cmd=self.add_folder)], self.b_add)

    def open_settings(self):
        mode, opened = self.settings.get("theme", "auto"), self.settings.get("ribbon", True)
        items = [T("design")]
        for value, text in (("auto", T("as_windows")), ("light", T("light")), ("dark", T("dark"))):
            items.append(dict(text=text, icon="\uE73E" if value == mode else "", cmd=lambda v=value: self.set_theme(v)))
        items += [
            None,
            dict(text=T("bar_hide" if opened else "bar_show"), icon="\uE70E" if opened else "\uE70D", key=shortcut("F1"), cmd=self.toggle_ribbon),
            None,
            dict(text=T("reconnect"), icon="\uE72C", cmd=self.reconnect),
            dict(text=T("switch_dev"), icon="\uE8AB", cmd=self.next_device, on=len(self._seen) > 1),
        ]
        self.menu_below(items, self.b_set, right=True)

    def open_languages(self):
        items = ["Language · Sprache · Idioma · Langue"]
        for code, name in LANGUAGES.items():
            items.append(dict(text=name, img=self.flag_img[code], key="✓" if code == LANG else "", emph=code == LANG, cmd=lambda c=code: self.set_language(c)))
        self.menu_below(items, self.b_lang, right=True)

    def select_all(self):
        self.tree.selection_set(self.tree.get_children())

    # --- Bilder: Dateisymbole, App-Icons, Fortschrittsbalken ---------------------------
    def rebuild_images(self):
        line = self.f_list.metrics("linespace")
        self.file_px = max(14, line - 2)
        self.app_px = max(16, line + 4)
        self.kind_img = {}
        for kind, (glyph, color, _e) in FILE_KINDS.items():
            im = Image.new("RGBA", (self.file_px + 6, self.file_px))
            try:
                f = ImageFont.truetype(ICON_FONT_FILE, round(self.file_px * 0.9))
                ImageDraw.Draw(im).text((self.file_px / 2, self.file_px / 2), glyph, font=f, fill=color, anchor="mm")
            except OSError:  # Symbolschrift fehlt: farbiges Quadrat
                ImageDraw.Draw(im).rounded_rectangle([2, 2, self.file_px - 3, self.file_px - 3], 3, fill=color)
            self.kind_img[kind] = ImageTk.PhotoImage(im)
        self.flag_img = {code: ImageTk.PhotoImage(flag_image(code, self.px(17))) for code in LANGUAGES}
        if hasattr(self, "b_lang"):
            self.b_lang.icon.configure(image=self.flag_img[LANG])
        self._blank = tk.PhotoImage(width=self.app_px, height=self.app_px)
        self.icon_img = {b: self._app_photo(im) for b, im in self.icon_src.items()}
        self._bars: dict[int, ImageTk.PhotoImage] = {}

    def bar_image(self, pct: int) -> ImageTk.PhotoImage:
        if pct not in self._bars:
            s, w, h = 4, self.px(110), max(5, self.px(6))
            im = Image.new("RGBA", ((w + self.px(12)) * s, h * s))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([0, 0, w * s, h * s - 1], h * s // 2, fill=self.pal["track"])
            if pct:
                d.rounded_rectangle([0, 0, max(h * s, w * s * pct // 100), h * s - 1], h * s // 2, fill=self.pal["accent"])
            self._bars[pct] = ImageTk.PhotoImage(im.resize((im.width // s, h), Image.LANCZOS))
        return self._bars[pct]

    def _app_photo(self, im: Image.Image) -> ImageTk.PhotoImage:
        px = self.app_px
        im = im.resize((px, px), Image.LANCZOS)
        if im.getpixel((0, 0))[3] > 200:  # Icon kommt eckig -> iOS-typische Rundung ergaenzen
            s = 4
            mask = Image.new("L", (px * s, px * s), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, px * s - 1, px * s - 1], radius=int(px * s * 0.225), fill=255)
            im.putalpha(mask.resize((px, px), Image.LANCZOS))
        return ImageTk.PhotoImage(im)

    def on_icon(self, bundle: str, data: bytes, serial: str):
        if serial != self.serial:
            return
        try:
            self.icon_src[bundle] = Image.open(io.BytesIO(data)).convert("RGBA")
        except Exception:  # noqa: BLE001
            return
        self.icon_img[bundle] = self._app_photo(self.icon_src[bundle])
        if self.apps_tree.exists(bundle):
            self.apps_tree.item(bundle, image=self.icon_img[bundle])

    def load_icons(self):
        serial = self.serial
        ids = [b for _t, b in self.apps if b not in self.icon_src]
        if ids:
            self.op(lambda: self.be.fetch_icons(ids, lambda b, d: self.be.ui.put(lambda: self.on_icon(b, d, serial))),
                    err=lambda _e: None, lane=None)

    # --- Lange Namen in der Mitte kuerzen --------------------------------------------
    def elide(self, text: str, width: int) -> str:
        cw = self._char_w

        def w(c):
            if c not in cw:
                cw[c] = self.f_list.measure(c)
            return cw[c]

        if sum(map(w, text)) <= width:
            return text
        # hinten rund 40 % behalten: dort stehen Folge, Aufloesung und Endung
        room = width - w("…")
        tail, used = len(text), 0
        while tail > 0 and used + w(text[tail - 1]) <= room * 0.4:
            tail -= 1
            used += w(text[tail])
        head = 0
        while head < tail and used + w(text[head]) <= room:
            used += w(text[head])
            head += 1
        return text[:head] + "…" + text[tail:]

    def schedule_elide(self):
        if self._elide_job:
            self.after_cancel(self._elide_job)
        self._elide_job = self.after(60, self.apply_elide)

    def name_width(self) -> int:
        return self.tree.column("#0", "width") - self.file_px - 22

    def apply_elide(self):
        self._elide_job = None
        t = self.tree
        # Bei wenig Platz faellt "Typ" weg, die Dateiart zeigt schon das Symbol
        rest = t.winfo_width() - sum(t.column(c, "width") for c in ("mtime", "kind", "size"))
        cols = ("mtime", "kind", "size") if rest >= self.px(280) else ("mtime", "size")
        if tuple(map(str, t.cget("displaycolumns"))) != cols:
            t.configure(displaycolumns=cols)
            # Tk verteilt den frei gewordenen Platz nicht von selbst neu
            t.column("#0", width=max(160, t.winfo_width() - 4 - sum(t.column(c, "width") for c in cols)))
            self.update_idletasks()
        width = self.name_width()
        for iid in self.tree.get_children():
            self.tree.item(iid, text=self.elide(iid, width))

    # --- Zustand ---------------------------------------------------------------
    def set_busy(self, busy: bool):
        self.busy = busy
        self.update_nav()

    def update_buttons(self):
        n = len(self.tree.selection())
        ready = self.bundle is not None and not self.busy
        shown = len(self.tree.get_children())
        for on, buttons in (
            (self.bundle is not None, (self.b_add, self.r_files, self.r_folder)),
            (ready, (self.b_mkdir, self.r_mkdir)),
            (ready and n > 0, (self.b_down, self.r_down, self.b_del, self.r_del, self.r_cut, self.r_copy, self.b_cut, self.b_copy)),
            (ready and n == 1, (self.b_ren, self.r_ren)),
            (ready and n < shown, (self.r_all,)),
            (n > 0, (self.r_none,)),
            (ready and shown > 0, (self.r_inv,)),
            (self.can_paste(self.cwd), (self.r_paste, self.b_paste)),
        ):
            for b in buttons:
                b.set_enabled(on)
        for b in (self.r_paste, self.b_paste):
            b.set_emph(self.can_paste(self.cwd))
        self.b_back.set_enabled(ready and bool(self.history))
        self.b_up.set_enabled(ready and self.cwd != ROOT_DIR)

    def app_title(self, bundle) -> str:
        return next((t for t, b in self.apps if b == bundle), bundle)

    def update_nav(self):
        p = self.pal
        parts = [(self.device_name or (T("connecting") if self.state == "connecting" else T("no_device")), ROOT_DIR)]
        if self.bundle:
            parts += [(self.app_title(self.bundle), ROOT_DIR), (T("documents"), ROOT_DIR)]
            acc = ROOT_DIR
            for seg in [s for s in self.cwd[len(ROOT_DIR):].split("/") if s]:
                acc = posixpath.join(acc, seg)
                parts.append((seg, acc))
        state = (parts, id(p))
        if state != getattr(self, "_crumb_state", None):
            self._crumb_state = state
            for w in self.crumbs.winfo_children():
                w.destroy()
            for i, (text, target) in enumerate(parts):
                if i:
                    tk.Label(self.crumbs, text="›", bg=p["bg"], fg=p["dim"], font=self.f_crumb).pack(side="left", padx=4)
                lbl = tk.Label(self.crumbs, text=text, bg=p["bg"], fg=p["fg"], font=self.f_crumb, padx=6, pady=2, cursor="hand2")
                lbl.pack(side="left")
                lbl.move_target = target if self.bundle else None
                lbl.bind("<Enter>", lambda _e, l=lbl: l.configure(bg=p["hover"]))
                lbl.bind("<Leave>", lambda _e, l=lbl: l.configure(bg=p["bg"]))
                lbl.bind("<Button-1>", lambda _e, t=target: self.goto(t))
        self.update_buttons()

    def on_selection(self):
        self.update_status()
        self.update_buttons()

    def update_status(self):
        if not self.bundle:
            return
        sel, shown, total = self.tree.selection(), len(self.tree.get_children()), len(self.rows)
        if sel:
            size = sum(self.rows[n][2] for n in sel if n in self.rows and not self.rows[n][1])
            self.say(T("selected", count=len(sel), total=shown) + (f", {fmt_size(size)}" if size else ""))
        elif shown != total:
            self.say(T("found", shown=shown, total=total))
        else:
            self.say(T("items", total))

    def say(self, text: str):
        self.status.configure(text=text)

    def show_space(self, space):
        self._space = space
        if not space:
            self.space_lbl.pack_forget()
            self.space_bar.pack_forget()
            return
        free, total = space
        self.space_lbl.configure(text=T("free", free=fmt_size(free), total=fmt_size(total)))
        self.space_bar.configure(value=1000 * (total - free) / max(total, 1))
        appears = not self.space_bar.winfo_ismapped()
        self.space_bar.pack(fill="x", pady=(0, 4))
        self.space_lbl.pack(fill="x")
        if appears and self.bundle and self.apps_tree.exists(self.bundle):  # die App-Liste wird dadurch niedriger
            self.update_idletasks()
            self.apps_tree.see(self.bundle)

    def fail(self, e: BaseException):
        self.set_busy(False)
        msg = friendly_error(e)
        self.say(msg.splitlines()[0])
        messagebox.showerror(APP_TITLE, msg, parent=self)

    # --- Verbindung ----------------------------------------------------
    def reset_device_view(self):
        self.bundle = None
        self.apps, self.rows, self.history = [], {}, []
        self.clip, self.clip_bundle = [], None
        self.end_drag()
        if self.popup:
            self.popup.close()
        self.cwd = ROOT_DIR
        self.busy = False
        self.search_var.set("")
        self.show_space(None)
        self.empty_lbl.place_forget()
        self.tree.delete(*self.tree.get_children())
        self.apps_tree.delete(*self.apps_tree.get_children())

    def show_overlay(self, title: str, text, button: bool):
        """title und text sind Textschluessel; text darf auch eine Funktion sein, die den Text liefert."""
        self._overlay = (title, text, button)
        self.ov_title.configure(text=T(title))
        self.ov_text.configure(text=text() if callable(text) else T(text))
        if button:
            self.ov_btn.pack(pady=(22, 0))
        else:
            self.ov_btn.pack_forget()
        self.overlay.place(x=0, y=0, relwidth=1, relheight=1)
        self.overlay.lift()

    def poll_devices(self):
        self.after(1000, self.poll_devices)
        if self._polling:
            return
        self._polling = True

        def done(serials):
            self._polling = False
            self.on_devices(set(serials))

        # Fehler (z. B. Apple-Dienst nicht erreichbar) wie "kein Geraet" behandeln
        self.be.submit(self.be.list_usb, done, lambda _e: done(()), lane=None)

    def on_devices(self, serials: set):
        new = serials - self._seen
        self._seen = serials
        if self.state == "connected":
            if self.serial not in serials:
                self.on_lost()
        elif self.state == "connecting":
            if not serials and time.monotonic() - self._last_attempt > 2:  # waehrend des Verbindens abgezogen
                self.disconnect("searching")
                self.show_overlay("no_device", "hint_plug", True)
        elif not serials:
            if self.state == "error":  # Geraet nach Fehler wieder abgezogen
                self.state = "searching"
                self.show_overlay("no_device", "hint_plug", True)
        elif new or time.monotonic() - self._last_attempt > 4:
            # frisch angesteckt - oder erneuter Versuch, falls z. B. noch "Vertrauen" bestaetigt werden muss
            self.connect()

    def disconnect(self, state: str):
        """Alles verwerfen, was sich auf das bisherige Geraet bezieht."""
        self._gen += 1
        self.be.abort_all()
        self.state = state
        self.serial = None
        self.device_name = ""
        self._intake.clear()
        for j in self.jobs:
            if j.state in ("wait", "run"):
                j.cancel.set()
                j.state, j.error = "error", T("disconnected")
        self.running = None
        self.reset_device_view()
        self.update_nav()
        self.say(T("not_connected"))
        self.render_jobs()

    def on_lost(self):
        self.disconnect("lost")
        self.show_overlay(
            "lost", "hint_lost", True,
        )

    def reconnect(self):
        if self.active_jobs() and not messagebox.askyesno(
            APP_TITLE, T("ask_reconnect"), icon="warning", parent=self
        ):
            return
        self.connect()

    def next_device(self):
        others = sorted(self._seen)
        if len(others) < 2:
            return
        i = others.index(self.serial) if self.serial in others else -1
        target = others[(i + 1) % len(others)]
        if self.active_jobs() and not messagebox.askyesno(
            APP_TITLE, T("ask_switch"), icon="warning", parent=self
        ):
            return
        self.connect(target)

    def connect(self, prefer: str | None = None):
        retry = self.state == "error"  # automatischer neuer Versuch: Hinweis stehen lassen statt flackern
        self.disconnect("connecting")
        self._last_attempt = time.monotonic()
        self.update_nav()
        self.say(T("connecting_dev"))
        if not retry:
            self.show_overlay("connecting", "wait", False)

        def ok(res):
            self.device_name, self.apps, self.serial = res
            self.state = "connected"
            self._seen = self._seen | {self.serial}
            self.overlay.place_forget()
            self._overlay = None
            if self.serial != self._icon_serial:  # anderes Geraet -> Icons neu laden
                self.icon_src.clear()
                self.icon_img.clear()
                self._icon_serial = self.serial
            self.populate_apps()
            self.update_nav()
            if not self.apps:
                self.say(T("no_apps"))
                return
            ids = [b for _t, b in self.apps]
            hidden = set(self.settings.get("hidden_apps", []))
            # Vorauswahl: Standard-App -> zuletzt benutzte App -> erste sichtbare App
            last = self.settings.get("last_apps", {}).get(self.serial) or self.settings.get("last_app")
            wanted = [self.settings.get("default_app"), last]
            first = next((b for b in wanted if b in ids and b not in hidden), None) or next((b for b in ids if b not in hidden), ids[0])
            self._icons_pending = True
            self._app_mod = False
            self._open_app(first)

        def err(e):
            no_device = type(e).__name__ in NO_DEVICE
            self.state = "searching" if no_device else "error"
            self.device_name = ""
            self.update_nav()
            self.say(T("not_connected"))
            if no_device:
                self.show_overlay("no_device", "hint_plug", True)
            else:
                self.show_overlay("cannot_connect", lambda: friendly_error(e), True)

        self.op(lambda: self.be.connect(prefer), ok, err)

    # --- App-Liste: aktive Apps oben (fett), ausgeblendete darunter (grau, einklappbar) -------
    def populate_apps(self):
        tree = self.apps_tree
        hidden = set(self.settings.get("hidden_apps", []))
        default = self.settings.get("default_app")
        tree.delete(*tree.get_children())
        rest = [(t, b) for t, b in self.apps if b in hidden]

        def add(title, bundle, tag):
            tree.insert("", "end", iid=bundle, text=" " + title + ("  ★" if bundle == default else ""), tags=(tag,),
                        image=self.icon_img.get(bundle, self._blank))

        for title, bundle in self.apps:
            if bundle not in hidden:
                add(title, bundle, "main")
        if rest:
            is_open = self.settings.get("more_open", False)
            tree.insert("", "end", iid=self.SEP, text=f" {chr(0x25BE) if is_open else chr(0x25B8)}  {T('more_apps', count=len(rest))}", tags=("sep",))
            if is_open:
                for title, bundle in rest:
                    add(title, bundle, "dim")
        if self.bundle and tree.exists(self.bundle):
            tree.selection_set(self.bundle)

    def toggle_more(self):
        self.settings["more_open"] = not self.settings.get("more_open", False)
        self.save_settings()
        top = self.apps_tree.yview()[0]
        self.populate_apps()
        self.apps_tree.yview_moveto(top)
        if self.settings["more_open"]:
            kids = self.apps_tree.get_children()
            self.apps_tree.see(kids[min(len(kids) - 1, kids.index(self.SEP) + 3)])

    def on_apps_click(self, event):
        if self.apps_tree.identify_row(event.y) == self.SEP:
            self.toggle_more()
            return "break"
        self._app_mod = bool(event.state & 0x5)  # Strg (0x4) oder Umschalt (0x1) gedrueckt
        return None

    def set_default_app(self):
        if len(self._ctx_apps) != 1:
            return
        b = self._ctx_apps[0]
        if self.settings.get("default_app") == b:
            self.settings.pop("default_app", None)  # nochmal gewaehlt -> Standard aufheben
        else:
            self.settings["default_app"] = b
            self.settings["hidden_apps"] = [h for h in self.settings.get("hidden_apps", []) if h != b]
        self.save_settings()
        self.populate_apps()

    def on_apps_context(self, event):
        row = self.apps_tree.identify_row(event.y)
        if not row or row == self.SEP:
            return
        sel = [s for s in self.apps_tree.selection() if s != self.SEP]
        # Rechtsklick in die Auswahl -> alle markierten Apps; sonst nur die angeklickte
        targets = self._ctx_apps = sel if row in sel else [row]
        hidden = set(self.settings.get("hidden_apps", []))
        n = len(targets)
        hide = any(t not in hidden for t in targets)
        is_default = n == 1 and targets[0] == self.settings.get("default_app")
        self.show_menu([
            dict(text=T("hide" if hide else "unhide", n), icon="\uE74B" if hide else "\uE74A", cmd=self.toggle_app_hidden),
            dict(text=T("default_unset" if is_default else "default_set"), icon="\uE734", cmd=self.set_default_app, on=n == 1),
        ], event.x_root, event.y_root)

    def toggle_app_hidden(self):
        targets = self._ctx_apps
        hidden = list(self.settings.get("hidden_apps", []))
        if any(t not in hidden for t in targets):  # mindestens eine sichtbar -> alle ausblenden
            hidden += [t for t in targets if t not in hidden]
            if self.settings.get("default_app") in targets:  # ausgeblendete App kann nicht Standard sein
                self.settings.pop("default_app", None)
        else:
            hidden = [h for h in hidden if h not in targets]
        self.settings["hidden_apps"] = hidden
        self.save_settings()
        self.populate_apps()

    def apps_select_all(self, _e=None):
        self.apps_tree.selection_set([i for i in self.apps_tree.get_children() if i != self.SEP])
        return "break"

    def open_selected_app(self, _e=None):
        if self.apps_tree.focus() == self.SEP:
            self.toggle_more()
            return
        sel = self.apps_tree.selection()
        if len(sel) == 1 and not self.busy:
            self._open_app(sel[0])

    def on_app_selected(self, _e=None):
        tree = self.apps_tree
        sel = list(tree.selection())
        if self.SEP in sel:  # Trennzeile ist nicht auswaehlbar
            tree.selection_remove(self.SEP)
            return
        if not sel:
            return
        if self.busy:  # waehrend einer Aktion nicht wechseln
            if self.bundle and sel != [self.bundle] and tree.exists(self.bundle):
                tree.selection_set(self.bundle)
            return
        # Mehrfachauswahl und Strg/Umschalt-Klick markieren nur (Enter oder Doppelklick oeffnet)
        if len(sel) == 1 and not self._app_mod:
            self._open_app(sel[0])

    def _leftovers(self, bundle):
        active = self.running.tmp if self.running else None
        return [p for s, b, p in self.settings.get("leftovers", []) if s == self.serial and b == bundle and p != active]

    def _open_app(self, bundle: str):
        if bundle == self.bundle:
            return
        self.bundle = bundle
        self.settings.setdefault("last_apps", {})[self.serial] = bundle  # je Geraet merken
        self.save_settings()
        self.cwd = ROOT_DIR
        self.history.clear()
        self.rows = {}
        self.search_var.set("")
        self.tree.delete(*self.tree.get_children())
        self.empty_lbl.place_forget()
        if self.apps_tree.exists(bundle):
            self.apps_tree.selection_set(bundle)
            self.apps_tree.see(bundle)
        self.set_busy(True)
        self.say(T("opening"))
        leftovers = self._leftovers(bundle)

        def ok(cleaned):
            if cleaned:
                self.settings["leftovers"] = [x for x in self.settings.get("leftovers", []) if x[2] not in cleaned]
                self.save_settings()
            self.set_busy(False)
            self.reload()
            self._load_pending_icons()

        def err(e):
            self.bundle = None
            self.apps_tree.selection_remove(self.apps_tree.selection())
            self._load_pending_icons()
            self.fail(e)

        self.op(lambda: self.be.open_app(bundle, leftovers), ok, err)

    def _load_pending_icons(self):
        if self._icons_pending:
            self._icons_pending = False
            self.load_icons()

    # --- Verzeichnis ---------------------------------------------------
    def goto(self, path: str, remember: bool = True):
        if self.bundle and not self.busy and path != self.cwd:
            if remember:
                self.history.append(self.cwd)
            self.cwd = path
            self.search_var.set("")
            self.reload()

    def go_back(self):
        if self.history and not self.busy:
            self.goto(self.history.pop(), remember=False)

    def go_up(self):
        if self.cwd != ROOT_DIR:
            self.goto(posixpath.dirname(self.cwd))

    def reload(self, quiet: bool = False, select=None, note: str = ""):
        """quiet: im Hintergrund auffrischen, ohne die Bedienung zu sperren."""
        if not self.bundle or (self.busy and not quiet):
            return
        if not quiet:
            self.set_busy(True)
        place = (self.bundle, self.cwd)

        def ok(res):
            if not quiet:
                self.busy = False
            if place == (self.bundle, self.cwd):
                rows, space = res
                self.rows = {name: (name, is_dir, size, mtime) for name, is_dir, size, mtime in rows}
                self.show_space(space)
                self.fill_tree(select)
                if note:
                    self.after(80, lambda: self.say(note))  # nach dem Auswahl-Ereignis, das den Text sonst ersetzt
            self.update_nav()

        def err(e):
            if not quiet:
                self.fail(e)

        self.op(lambda: self.be.list_dir(place[1]), ok, err)

    def refresh_soon(self):
        if self._refresh_job is None:
            def run():
                self._refresh_job = None
                self.reload(quiet=True)

            self._refresh_job = self.after(700, run)

    def fill_tree(self, select=None):
        """Zeigt self.rows gefiltert und sortiert; Auswahl und Position bleiben erhalten."""
        t = self.tree
        col, desc = self.settings.get("sort", ["#0", False])
        keys = {
            "#0": lambda r: natural_key(r[0]),
            "mtime": lambda r: r[3] or datetime.datetime.min,
            "kind": lambda r: (kind_of(r[0], r[1]), natural_key(r[0])),
            "size": lambda r: r[2],
        }
        for c, title in self.COLS.items():
            text = T(title)
            t.heading(c, text=text + ("  ▼" if desc else "  ▲") if c == col else text)
        needle = self.search_var.get().strip().casefold()
        rows = sorted((r for r in self.rows.values() if needle in r[0].casefold()), key=lambda r: natural_key(r[0]))
        rows.sort(key=keys.get(col, keys["#0"]), reverse=desc)
        rows.sort(key=lambda r: not r[1])  # Ordner immer zuerst
        keep, top = ([select] if isinstance(select, str) else list(select)) if select else t.selection(), t.yview()[0]
        t.delete(*t.get_children())
        width = self.name_width()
        for name, is_dir, size, mtime in rows:
            kind = "folder" if is_dir else KIND_BY_EXT.get(os.path.splitext(name)[1].lstrip(".").lower(), "other")
            t.insert("", "end", iid=name, text=self.elide(name, width), image=self.kind_img[kind], tags=self.row_tags(name),
                     values=(fmt_date(mtime), kind_of(name, is_dir), "" if is_dir else fmt_size(size)))
        keep = [n for n in keep if t.exists(n)]
        if keep:
            t.selection_set(keep)
        t.yview_moveto(top)
        if select and keep:
            t.see(keep[0])
        if rows or not self.bundle or self.busy:
            self.empty_lbl.place_forget()
        else:
            self.empty_lbl.configure(text=T("no_hits" if needle else "empty"))
            self.empty_lbl.place(relx=0.5, rely=0.4, anchor="center")
        self.on_selection()

    def sort_by(self, col: str):
        cur, desc = self.settings.get("sort", ["#0", False])
        # Datum und Groesse beginnen mit dem Neuesten bzw. Groessten
        self.settings["sort"] = [col, not desc] if col == cur else [col, col in ("mtime", "size")]
        self.save_settings()
        self.fill_tree()

    def on_search(self):
        if self.search_var.get():
            self.b_clear.pack(side="right", before=self.search)
        else:
            self.b_clear.pack_forget()
        if self.bundle and not self.busy:
            self.fill_tree()

    def clear_search(self):
        self.search_var.set("")

    def on_double(self, event):
        if event.type == tk.EventType.ButtonPress and not self.tree.identify_row(event.y):
            return  # Doppelklick auf Spaltenkopf oder leere Flaeche
        sel = self.tree.selection()
        if len(sel) == 1 and self.rows.get(sel[0], (0, False))[1]:
            self.goto(posixpath.join(self.cwd, sel[0]))

    def on_context(self, event):
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        elif not row:
            self.tree.selection_set([])
        n = len(self.tree.selection())
        ready = self.bundle is not None and not self.busy
        # Rechtsklick auf einen einzelnen Ordner: in diesen Ordner einfuegen, sonst in den angezeigten
        into = row if row and n == 1 and self.rows[row][1] and posixpath.join(self.cwd, row) not in self.clip else None
        target = posixpath.join(self.cwd, into) if into else self.cwd
        can, some = self.can_paste(target), ready and n > 0
        count = len(self.clip)
        paste = T("paste") if not can else T("paste_into", count, folder=self.elide(into, self.px(200))) if into else T("paste_here", count)
        items = [dict(text=T("open"), icon="\uE838", key=T("enter"), cmd=lambda: self.goto(posixpath.join(self.cwd, row)))] if row and n == 1 and self.rows[row][1] else []
        items += [
            dict(text=T("save_pc") + " …", icon="\uE896", cmd=self.download_selected, on=some),
            None,
            dict(text=T("cut"), icon="\uE8C6", key=shortcut("X"), cmd=self.cut_selected, on=some),
            dict(text=T("copy"), icon="\uE8C8", key=shortcut("C"), cmd=self.copy_selected, on=some),
            dict(text=paste, icon="\uE77F", key="" if into else shortcut("V"), cmd=lambda: self.paste(target), on=can, emph=True),
            None,
            dict(text=T("rename") + " …", icon="\uE8AC", key="F2", cmd=self.rename_selected, on=ready and n == 1),
            dict(text=T("delete"), icon="\uE74D", key=T("del"), cmd=self.delete_selected, on=some),
            None,
            dict(text=T("new_folder") + " …", icon="\uE8F4", cmd=self.new_folder, on=ready),
            dict(text=T("sel_all"), icon="\uE8B3", key=shortcut("A"), cmd=self.select_all, on=ready and bool(self.rows)),
            dict(text=T("refresh"), icon="\uE72C", key="F5", cmd=self.reload, on=ready),
        ]
        self.show_menu(items, event.x_root, event.y_root)

    # --- Aktionen ----------------------------------------------------------
    def new_folder(self):
        if not self.bundle or self.busy:
            return
        gen, cwd = self._gen, self.cwd
        name = NameDialog(self, T("new_folder"), T("create")).run()
        if name and gen == self._gen:
            self._change(lambda: self.be.mkdir(posixpath.join(cwd, name)), name)

    def rename_selected(self):
        sel = self.tree.selection()
        if len(sel) != 1 or not self.bundle or self.busy:
            return
        gen, cwd, old = self._gen, self.cwd, sel[0]
        dlg = NameDialog(self, T("rename"), T("rename"), old)
        name = dlg.run(dlg.entry)
        if name and name != old and gen == self._gen:
            self._change(lambda: self.be.rename(posixpath.join(cwd, old), posixpath.join(cwd, name)), name,
                         moved=[(posixpath.join(cwd, old), posixpath.join(cwd, name))])

    def _change(self, coro_fn, select=None, note="", moved=()):
        """moved: [(alter Pfad, neuer Pfad oder None)] - haelt Verlauf und Zwischenablage aktuell."""
        self.set_busy(True)

        def ok(_r):
            for old, new in moved:
                def fix(paths):
                    inside = lambda p: p == old or p.startswith(old + "/")  # noqa: E731
                    return [(new + p[len(old):] if inside(p) else p) for p in paths if new or not inside(p)]

                self.history = fix(self.history)
                if self.clip_bundle == self.bundle:
                    self.clip = fix(self.clip)
            self.set_busy(False)
            self.reload(select=select, note=note)

        def err(e):
            self.fail(e)
            self.reload()

        self.op(coro_fn, ok, err)

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel or not self.bundle or self.busy:
            return
        gen, cwd = self._gen, self.cwd
        more = "\n" + T("and_more", count=len(sel) - 8) if len(sel) > 8 else ""
        if not messagebox.askyesno(
            T("delete"), T("delete_ask", len(sel)) + "\n\n" + "\n".join(sel[:8]) + more,
            icon="warning", parent=self,
        ) or gen != self._gen:
            return
        self._change(lambda: self.be.remove([posixpath.join(cwd, n) for n in sel]), moved=[(posixpath.join(cwd, n), None) for n in sel])

    # --- Verschieben auf dem Geraet ---------------------------------------------------
    def can_move(self, sources, dest: str | None) -> bool:
        return bool(
            sources and dest and self.bundle and not self.busy
            and (sources is not self.clip or self.clip_bundle == self.bundle)
            and all(posixpath.dirname(p) != dest and dest != p and not dest.startswith(p + "/") for p in sources)
        )

    def can_paste(self, dest: str) -> bool:
        if self.clip_cut:
            return self.can_move(self.clip, dest)
        inside = self.clip_bundle == self.bundle and any(dest == p or dest.startswith(p + "/") for p in self.clip)
        return bool(self.clip and self.bundle and not self.busy and not inside)

    def row_tags(self, name: str) -> tuple:
        cut = self.clip_cut and self.clip_bundle == self.bundle and posixpath.join(self.cwd, name) in self.clip
        return ("cut",) if cut else ()

    def _set_clip(self, cut: bool):
        sel = self.tree.selection()
        if not sel or not self.bundle or self.busy:
            return
        self.clip, self.clip_bundle, self.clip_cut = [posixpath.join(self.cwd, n) for n in sel], self.bundle, cut
        self.fill_tree()
        self.say(T("cut_done" if cut else "copy_done", len(sel)))

    def cut_selected(self):
        self._set_clip(True)

    def copy_selected(self):
        self._set_clip(False)

    def paste(self, dest: str | None = None):
        dest = dest or self.cwd
        if not self.can_paste(dest):
            if self.clip and self.clip_cut and self.bundle and self.clip_bundle != self.bundle:
                self.say(T("cut_one_app"))
            return
        if self.clip_cut:
            self.move_to(list(self.clip), dest)
            return
        bundle, src_bundle, sources = self.bundle, self.clip_bundle, list(self.clip)
        self._intake.append((True, bundle, lambda: self.be.plan_copy(bundle, src_bundle, sources, dest)))
        self._next_intake()

    def on_escape(self, _e=None):
        if self._drag:
            self.end_drag()
        elif self.clip:
            self.clip = []
            self.fill_tree()

    def on_press(self, event):
        self._press = None
        t = self.tree
        row = t.identify_row(event.y)
        if not row or t.identify_region(event.x, event.y) not in ("tree", "cell") or event.state & 0x5:
            return None
        marked = row in t.selection()
        self._press = (event.x_root, event.y_root, row, marked)
        if marked:  # Mehrfachauswahl beim Druecken behalten, sonst liesse sie sich nicht ziehen
            t.focus_set()
            t.focus(row)
            return "break"
        return None

    def on_drag_motion(self, event):
        if self._drag is None:
            if not self._press or self.busy or not self.bundle:
                return None
            x, y, _row, _m = self._press
            if abs(event.x_root - x) + abs(event.y_root - y) < 8:
                return None
            names = self.tree.selection()
            if not names:
                return None
            tip = tk.Toplevel(self)
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            lbl = tk.Label(tip, font=self.f_ui, bg=self.pal["hover"], fg=self.pal["fg"], padx=10, pady=5,
                           highlightthickness=1, highlightbackground=self.pal["dim"])
            lbl.pack()
            what = self.elide(names[0], self.px(220)) if len(names) == 1 else T("items", len(names))
            self._drag = {"src": [posixpath.join(self.cwd, n) for n in names], "what": what, "tip": tip, "lbl": lbl,
                          "dest": None, "mark": None, "place": (self._gen, self.bundle)}
            self._drag_scroll()
        self._drag_update(event.x_root, event.y_root)
        return "break"

    def _drag_target(self, x: int, y: int):
        """(Zielordner, hervorzuhebendes Element) unter dem Mauszeiger."""
        w = self.winfo_containing(x, y)
        t, src = self.tree, self._drag["src"]
        dest = mark = None
        if w is t:
            row = t.identify_row(y - t.winfo_rooty())
            if row and self.rows.get(row, (0, False))[1]:
                dest, mark = posixpath.join(self.cwd, row), row
        elif w is not None and getattr(w, "move_target", None):
            dest, mark = w.move_target, w
        elif w in (self.b_up, self.b_up.icon, self.b_up.lbl) and self.cwd != ROOT_DIR:
            dest = posixpath.dirname(self.cwd)
        return (dest, mark) if self.can_move(src, dest) else (None, None)

    def _drag_mark(self, mark, on: bool):
        if isinstance(mark, str):
            if self.tree.exists(mark):
                self.tree.item(mark, tags=("drop",) if on else self.row_tags(mark))
        elif mark is not None and mark.winfo_exists():
            mark.configure(bg=self.pal["accent" if on else "bg"], fg=self.pal["bg" if on else "fg"])

    def _drag_update(self, x: int, y: int):
        d = self._drag
        dest, mark = self._drag_target(x, y)
        if mark is not d["mark"]:
            self._drag_mark(d["mark"], False)
        self._drag_mark(mark, True)
        d["dest"], d["mark"], d["pos"] = dest, mark, (x, y)
        name = self.place_name(dest) if dest else ""
        d["lbl"].configure(text=T("move_tip", what=d["what"], folder=self.elide(name, self.px(220))) if dest else d["what"])
        d["tip"].geometry(f"+{x + 16}+{y + 18}")

    def _drag_scroll(self):
        """Am oberen und unteren Rand der Liste weiterblaettern."""
        d = self._drag
        if not d:
            return
        if "pos" in d:
            x, y = d["pos"]
            t = self.tree
            top, h, edge = t.winfo_rooty(), t.winfo_height(), self.px(36)
            if t.winfo_rootx() <= x < t.winfo_rootx() + t.winfo_width():
                step = -2 if top <= y < top + edge + self.px(20) else 2 if top + h - edge < y <= top + h else 0
                if step:
                    t.yview_scroll(step, "units")
                    self._drag_update(x, y)
        d["job"] = self.after(90, self._drag_scroll)

    def end_drag(self):
        d, self._drag, self._press = self._drag, None, None
        if d:
            if "job" in d:
                self.after_cancel(d["job"])
            self._drag_mark(d["mark"], False)
            d["tip"].destroy()

    def on_release(self, event):
        self.schedule_elide()  # Spaltenbreite koennte geaendert worden sein
        press, d = self._press, self._drag
        if d is None:
            self._press = None
            if press and press[3] and self.tree.exists(press[2]):  # einfacher Klick in eine Mehrfachauswahl
                self.tree.selection_set(press[2])
            return
        self._drag_update(event.x_root, event.y_root)
        dest, src, place = d["dest"], d["src"], d["place"]
        self.end_drag()
        if dest and place == (self._gen, self.bundle):
            self.move_to(src, dest)

    def place_name(self, path: str) -> str:
        return T("documents") if path == ROOT_DIR else posixpath.basename(path)

    def move_to(self, sources: list[str], dest: str):
        if not self.can_move(sources, dest):
            return
        for j in self.active_jobs():
            used = [(j.bundle, j.dst if j.up else j.src), (j.src_bundle, j.src)]
            if any(b == self.bundle and (path == p or path.startswith(p + "/")) for b, path in used for p in sources):
                messagebox.showinfo(APP_TITLE, T("busy_file", name=j.name), parent=self)
                return
        gen = self._gen
        self.set_busy(True)

        def ok(res):
            items, taken = res
            self.set_busy(False)
            todo, rule = [], None
            left = sum(1 for i in items if i["old"])
            for it in items:
                choice = "new"
                if it["old"]:
                    left -= 1
                    folder = it["is_dir"] or it["old_dir"]
                    # "Ersetzen fuer alle" gilt nicht fuer Ordner, dort wird erneut gefragt
                    if rule is None or (rule == "replace" and folder):
                        answer = ConflictDialog(self, it, True, left, self.place_name(dest)).run()
                        if answer is None or gen != self._gen:
                            return
                        choice = answer[0]
                        if answer[1]:
                            rule = choice
                    else:
                        choice = rule
                if choice == "skip":
                    continue
                if choice == "both":
                    it["dst"] = posixpath.join(dest, unique_name(posixpath.basename(it["dst"]), taken))
                taken.add(posixpath.basename(it["dst"]))
                todo.append((it["src"], it["dst"], choice == "replace"))
            if not todo:
                self.update_status()
                return
            if self.clip and set(sources) & set(self.clip):
                self.clip = []
            note = T("moved", len(todo), folder=self.place_name(dest))
            names = [posixpath.basename(t[1]) for t in todo] if dest == self.cwd else None
            self._change(lambda: self.be.move(todo), select=names, note=note, moved=[(a, b) for a, b, _r in todo])

        def err(e):
            self.fail(e)
            self.reload()

        self.op(lambda: self.be.plan_move(sources, dest), ok, err)

    # --- Uebertragungen: Annahme ------------------------------------------------------
    def add_files(self):
        if self.bundle:
            paths = filedialog.askopenfilenames(title=T("pick_files"), parent=self)
            self.start_upload([os.path.normpath(p) for p in paths])

    def add_folder(self):
        if self.bundle:
            p = filedialog.askdirectory(title=T("pick_folder"), parent=self)
            self.start_upload([os.path.normpath(p)] if p else [])

    def on_drag_enter(self, event):
        if self._drop_hide:
            self.after_cancel(self._drop_hide)
            self._drop_hide = None
        if self.bundle and not self.drop_lbl.winfo_ismapped():
            place = " › ".join([self.app_title(self.bundle), T("documents"), *[s for s in self.cwd[len(ROOT_DIR):].split("/") if s]])
            self.drop_lbl.configure(text=T("drop_here", place=place))
            self.drop_lbl.place(relx=0.03, rely=0.05, relwidth=0.94, relheight=0.9)
            self.drop_lbl.lift()
        return COPY

    def on_drag_leave(self, event):
        def hide():
            self._drop_hide = None
            self.drop_lbl.place_forget()

        if self._drop_hide is None:  # kurz warten: beim Wechsel zwischen zwei Fenstern folgt sofort ein Enter
            self._drop_hide = self.after(120, hide)
        return COPY

    def on_drop(self, event):
        self.drop_lbl.place_forget()
        paths = [os.path.normpath(p) for p in self.tk.splitlist(event.data) if os.path.exists(p)]
        # erst zurueckkehren, damit der Explorer nicht auf unsere Dialoge wartet
        self.after(10, lambda: self.start_upload(paths))
        return COPY

    def start_upload(self, items: list[str]):
        if items and self.bundle:
            bundle, cwd = self.bundle, self.cwd
            self._intake.append((True, bundle, lambda: self.be.plan_upload(items, cwd)))
            self._next_intake()

    def download_selected(self):
        sel = self.tree.selection()
        if not sel or not self.bundle or self.busy:
            return
        gen, bundle = self._gen, self.bundle
        paths = [posixpath.join(self.cwd, n) for n in sel]
        target = filedialog.askdirectory(title=T("pick_target"), parent=self)
        if target and gen == self._gen and bundle == self.bundle:
            target = os.path.normpath(target)
            self._intake.append((False, bundle, lambda: self.be.plan_download(paths, target)))
            self._next_intake()

    def _next_intake(self):
        """Auftraege nacheinander pruefen, damit nie zwei Rueckfragen gleichzeitig offen sind."""
        if self._intake_active or not self._intake:
            return
        self._intake_active = True
        up, bundle, plan_fn = self._intake.pop(0)
        gen = self._gen
        self.say(T("preparing"))

        def finish():
            self._intake_active = False
            self._next_intake()

        def ok(plan):
            try:
                self.update_status()
                if gen == self._gen:
                    self.accept_plan(up, bundle, plan, gen)
            finally:
                finish()

        def err(e):
            try:
                if gen == self._gen:
                    self.say(friendly_error(e).splitlines()[0])
                    messagebox.showerror(APP_TITLE, friendly_error(e), parent=self)
            finally:
                finish()

        self.be.submit(plan_fn, ok, err)  # ohne op(): finish() muss auch nach einer Trennung laufen

    def resolve_conflicts(self, up: bool, plan, pending: set):
        """Liefert die zu kopierenden Dateien oder None bei Abbruch."""
        path = posixpath if up else os.path
        norm = (lambda s: s) if up else str.casefold
        taken, out, rule = plan["taken"], [], None
        left = sum(1 for f in plan["files"] if f["old"])
        for f in plan["files"]:
            parent, name = path.split(f["dst"])
            choice = "new"
            if f["old"]:
                left -= 1
                if rule is None:
                    res = ConflictDialog(self, f, up, left, f.get("move_to")).run()
                    if res is None:
                        return None
                    choice = res[0]
                    if res[1]:
                        rule = choice
                else:
                    choice = rule
            elif norm(name) in taken[parent] or f["dst"] in pending:
                choice = "both"  # gleicher Name zweimal im selben Auftrag oder schon in der Warteschlange
            if choice == "skip":
                continue
            if choice == "both":
                queued = {path.basename(p) for p in pending if path.dirname(p) == parent}
                name = unique_name(name, taken[parent] | queued if up else _Folded(taken[parent] | {norm(q) for q in queued}))
                f["dst"] = path.join(parent, name)
                f["old"] = None
            f["replace"] = choice == "replace"
            taken[parent].add(norm(name))
            out.append(f)
        return out

    def accept_plan(self, up: bool, bundle: str, plan, gen: int):
        pending = {j.dst for j in self.active_jobs() if j.up == up}
        files = self.resolve_conflicts(up, plan, pending)
        if files is None or gen != self._gen:
            return
        if plan["space"] and files:
            queued = sum(j.size - j.done for j in self.active_jobs() if j.up == up)
            need = queued + peak_space([(f["size"], f["old"][0] if f["old"] else 0) for f in files]) + SPACE_RESERVE
            if need > plan["space"][0] and not messagebox.askyesno(
                T("space_title"),
                T("space_ask", where=DEV if up else "PC", free=fmt_size(plan["space"][0]), need=fmt_size(need - SPACE_RESERVE)),
                icon="warning", default="no", parent=self,
            ):
                return
            if gen != self._gen:
                return
        if not self.active_jobs():  # vorige Runde ist abgeschlossen
            self.jobs.clear()
            self._samples.clear()
        dirs = plan["dirs"]
        if dirs and up:
            self.op(lambda: self.be.make_dirs(bundle, dirs), lambda _r: self.refresh_soon(), lane="xfer")
        elif dirs:
            for d in dirs:
                os.makedirs(d, exist_ok=True)
        self.jobs += [Job(up, bundle, f["src"], f["dst"], f["size"], f["replace"], f.get("src_bundle")) for f in files]
        self.render_jobs()
        self._kick()

    # --- Uebertragungen: Warteschlange ---------------------------------------------------
    def active_jobs(self) -> list[Job]:
        return [j for j in self.jobs if j.state in ("wait", "run")]

    def _kick(self):
        if self.running or self.state != "connected":
            return
        job = next((j for j in self.jobs if j.state == "wait"), None)
        if job is None:
            self.render_jobs()
            return
        self.running = job
        job.state = "run"
        if job.up:  # Zwischenname merken, damit er auch nach Absturz oder Abziehen entfernt werden kann
            self.settings.setdefault("leftovers", []).append([self.serial, job.bundle, job.tmp])
            self.save_settings()
        fn = self.be.upload_file if job.up else self.be.download_file

        def finished(state, error=""):
            job.state, job.error = state, error
            self.running = None
            if job.up and job.tmp_removed:
                self.settings["leftovers"] = [x for x in self.settings.get("leftovers", []) if x[2] != job.tmp]
                self.save_settings()
            if self._closing:
                self.destroy()
                return
            if state == "done" and job.up and job.bundle == self.bundle:
                self.refresh_soon()
            self.update_job(job)
            self._kick()

        def err(e):
            if isinstance(e, Cancelled):
                finished("cancel")
            else:
                finished("error", friendly_error(e).splitlines()[0])

        self.op(lambda: fn(job.bundle, job), lambda _r: finished("done"), err, lane="xfer")
        self.update_job(job)
        self._tick(job)

    def _tick(self, job):
        if self.running is not job:
            return
        self.update_job(job)
        self.update_xhead()
        self.after(200, lambda: self._tick(job))

    def job_view(self, j: Job):
        pct = 100 if j.state == "done" else min(100, 100 * j.done // j.size) if j.size else 0
        text = {
            "wait": T("job_wait", size=fmt_size(j.size)),
            "run": T("job_run", done=fmt_size(j.done), size=fmt_size(j.size)),
            "done": T("job_done", size=fmt_size(j.size)),
            "error": j.error,
            "cancel": T("job_cancel"),
        }[j.state]
        arrow = "→" if j.src_bundle else "↑" if j.up else "↓"
        return pct, f"{arrow}  {j.name}" + (f"  –  {j.error}" if j.state == "error" else ""), T("job_error") if j.state == "error" else text

    def update_job(self, j: Job):
        if self.xtree.exists(j.id):
            pct, name, text = self.job_view(j)
            self.xtree.item(j.id, image=self.bar_image(pct), text=name, tags=(j.state,),
                            values=(text, "✕" if j.state in ("wait", "run") else ""))
            if j.state == "run":
                self.xtree.see(j.id)

    def render_jobs(self):
        t = self.xtree
        t.delete(*t.get_children())
        if self._hide_job:
            self.after_cancel(self._hide_job)
            self._hide_job = None
        if not self.jobs:
            self.xpanel.pack_forget()
            return
        for j in self.jobs:
            t.insert("", "end", iid=j.id)
            self.update_job(j)
        t.configure(height=min(4, len(self.jobs)))
        active = bool(self.active_jobs())
        failed = any(j.state == "error" for j in self.jobs)
        if active or failed:
            self.xlist.pack(fill="x", pady=(0, 6))
        else:  # alles erledigt: nur noch die Zusammenfassung zeigen
            self.xlist.pack_forget()
            self._hide_job = self.after(10000, self.close_xfer)
        self.xpanel.pack(side="bottom", fill="x", before=self.main_area)
        self.update_xhead()

    def update_xhead(self):
        active = self.active_jobs()
        done = [j for j in self.jobs if j.state == "done"]
        failed = sum(1 for j in self.jobs if j.state == "error")
        p = self.pal
        if active:
            counted = [j for j in self.jobs if j.state in ("wait", "run", "done")]
            total, sent = sum(j.size for j in counted), sum(j.size if j.state == "done" else j.done for j in counted)
            now = time.monotonic()
            self._samples.append((now, sent))
            while len(self._samples) > 2 and now - self._samples[0][0] > 8:
                self._samples.popleft()
            t0, b0 = self._samples[0]
            speed = (sent - b0) / (now - t0) if now - t0 > 1 else 0
            info = T("progress", done=len(done), total=len(counted))
            if speed > 0:
                info += f", {fmt_eta((total - sent) / speed)}  ·  {fmt_size(speed)}/s"
            self.xhead.configure(text=T("transfers"), fg=p["fg"])
            self.xinfo.configure(text=info)
            self.xbar.configure(value=1000 * sent / total if total else 0)
            self.xbar.pack(side="right", padx=12)
            self.xbtn.configure(text=T("cancel_all"))
            return
        self.xbar.pack_forget()
        self.xbtn.configure(text=T("close"))
        size = fmt_size(sum(j.size for j in done))
        if failed:
            self.xhead.configure(text=T("failed", failed), fg=p["bad"])
            self.xinfo.configure(text=T("rest_done", files=T("files", len(done)), size=size) if done else "")
        elif done:
            targets = {(T("to_pc") if not j.up else T("to_app", app=self.app_title(j.bundle))) for j in done}
            self.xhead.configure(text="✓  " + T("copied", len(done), size=size, where=T("and").join(sorted(targets))), fg=p["ok"])
            self.xinfo.configure(text="")
        else:
            self.xhead.configure(text=T("job_cancel"), fg=p["fg"])
            self.xinfo.configure(text="")

    def cancel_job(self, j: Job):
        j.cancel.set()
        if j.state == "wait":
            j.state = "cancel"
            self.update_job(j)

    def on_xfer_click(self, event):
        row = self.xtree.identify_row(event.y)
        job = next((j for j in self.jobs if j.id == row), None)
        if job and self.xtree.identify_column(event.x) == "#2" and job.state in ("wait", "run"):
            self.cancel_job(job)
            self.update_xhead()
        return "break"

    def xfer_button(self):
        if self.active_jobs():
            for j in self.active_jobs():
                self.cancel_job(j)
        else:
            self.close_xfer()

    def close_xfer(self):
        if not self.active_jobs():
            self.jobs.clear()
            self.render_jobs()

    def on_close(self):
        if self.active_jobs():
            if not messagebox.askyesno(APP_TITLE, T("ask_quit"), icon="warning", parent=self):
                return
            for j in self.active_jobs():
                self.cancel_job(j)
            if self.running:  # kurz Zeit geben, die halbe Datei zu entfernen
                self._closing = True
                self.after(5000, self.destroy)
                return
        self.destroy()


class _Folded:
    """Namensmenge ohne Unterscheidung von Gross- und Kleinschreibung (Windows)."""

    def __init__(self, names):
        self.names = names

    def __contains__(self, name):
        return name.casefold() in self.names


def main():
    try:  # scharfe Darstellung auf hochaufloesenden Displays
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
