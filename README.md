<p align="center">
  <img src="icon.png" width="112" alt="App icon">
</p>

<h1 align="center">krodosch-transfer</h1>

<p align="center"><b>USB file transfer for iPad and iPhone</b></p>

<p align="center">
  Copy files and whole folders between a Windows PC and an iPad/iPhone over a USB cable.<br>
  No cloud, no account, no app needed on the device.
</p>

<p align="center">
  <b><img src="docs/flags/en.png" height="14" alt=""> English</b> ·
  <a href="README.de.md"><img src="docs/flags/de.png" height="14" alt=""> Deutsch</a> ·
  <a href="README.es.md"><img src="docs/flags/es.png" height="14" alt=""> Español</a> ·
  <a href="README.fr.md"><img src="docs/flags/fr.png" height="14" alt=""> Français</a>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Download the latest version</b></a> ·
  <a href="#installation">Installation</a> ·
  <a href="#how-to-use">How to use</a> ·
  <a href="#troubleshooting">Troubleshooting</a>
</p>

![Main window with the app list on the left and files on the right](docs/screenshots/en/main-light.png)

*All screenshots show sample data.*

## Features

- **Copy in both directions:** single files or complete folders with all subfolders
- **Drag & drop** from Windows Explorer
- **Transfer queue** with progress, speed and remaining time. Meanwhile you can keep working, add more files or cancel single ones
- **Tidy up on the device:** move, copy, rename, delete, create folders
- **Copy from app to app**, for example from one video player to another
- **Search and sort** by name, date, type and size
- **Automatic detection** when you plug in or unplug the device
- **Your own app list:** hide apps you do not need, choose a default app
- **Light and dark theme**, zoom from 70 to 200 %
- **Four languages:** English, German, Spanish and French, switchable at any time
- **Portable:** a single exe file, no installation

### Protection against data loss

- An existing file is only replaced once the new one has arrived completely. If you cancel, the original is kept.
- After each transfer, the app checks that the file size is correct.
- If something does not fit on the device, the app warns you beforehand.

## Requirements

| | |
|---|---|
| **PC** | Windows (tested with Windows 11, 64-bit) |
| **Device** | iPad or iPhone (tested with iPadOS and iOS 27.3.1) |
| **Cable** | a USB cable that transfers data, not a charge-only cable |
| **Driver** | **iTunes** from Apple, see step 1 |
| **On the device** | at least one app with file sharing, for example VLC |

## Installation

### 1. Install iTunes

Windows only recognizes an iPad or iPhone properly with Apple's driver, which comes with iTunes.

1. Open **[iTunes in the Microsoft Store](https://apps.microsoft.com/detail/9PB2MZ1ZMB1S)** and install it.
2. **Start iTunes once** and accept Apple's terms. You do not need to sign in.

You can close iTunes afterwards. It is not used for copying, it only has to stay installed.

> The newer [Apple Devices](https://apps.microsoft.com/detail/9NP83LWLPZ9K) app also includes a driver and should work as well. So far only iTunes has been tested.

### 2. Download krodosch-transfer

1. Download **`krodosch-transfer.exe`** from the [release page](../../releases/latest).
2. Put the file into a folder of its own, for example `Documents\krodosch-transfer`. The app stores its settings next to the exe.
3. Double-click to start it. The first start takes a few seconds.

> **Windows shows a warning on the first start?** The exe is not digitally signed, so “Windows protected your PC” may appear. Only download the file from this page. Choose **More info → Run anyway** to start it. If you would rather not, you can [build the app yourself](#build-it-yourself).

### 3. Connect the device

1. Connect the iPad or iPhone via USB and **unlock** it.
2. Confirm **“Trust This Computer”** on the device and enter its passcode.
3. The app connects by itself.

## How to use

### Copy files and folders to the device

On the left, select the app you want to copy to. Then drag files or folders from Explorer into the window, or click **Files to iPad/iPhone** or **Folder to iPad/iPhone** at the top.

![Drop area while dragging files in](docs/screenshots/en/drop.png)

The progress is shown at the bottom. Use the ✕ to cancel single files.

![Transfer queue with progress and remaining time](docs/screenshots/en/transfers.png)

If a file already exists, you decide what happens:

![Dialog for an existing file](docs/screenshots/en/conflict.png)

### Copy files to the PC

Select files or folders, click **Save to PC** and choose the destination folder.

### Move and copy on the device

Drag the selected items onto a folder, or onto the path bar at the top to move them out of a subfolder.

![Two files being dragged into a folder](docs/screenshots/en/move.png)

Or use cut, copy and paste from the right-click menu:

![Context menu with Paste highlighted](docs/screenshots/en/context-menu.png)

- **Moving** is instant, but only works within one app.
- **Copying** also works from one app to another. The data passes through the PC, so large files take a while.

### Change the language

The app starts in the language of Windows, or in English if that language is not available. To change it, click the **flag** at the top right. Every language is listed with its flag and its own name, so you can always find your way back. Running transfers continue.

![Language menu with flags](docs/screenshots/en/languages.png)

> The English, Spanish and French texts have not been checked by native speakers yet. Corrections are welcome: open an [issue](../../issues) or edit [`translations.py`](translations.py).

### Adjust the view

Collapse or expand the toolbar with the small arrow or **Ctrl+F1**. The gear lets you choose the light or dark theme.

| Collapsed toolbar | Dark theme |
|---|---|
| ![Collapsed toolbar](docs/screenshots/en/toolbar-collapsed.png) | ![Dark theme](docs/screenshots/en/main-dark.png) |

Right-click an app in the list to hide it or to set it as the default app.

### Keyboard shortcuts

| Key | Action |
|---|---|
| Ctrl+X / Ctrl+C / Ctrl+V | Cut / copy / paste |
| Ctrl+A | Select all |
| Ctrl+F | Search |
| F2 | Rename |
| Del | Delete (asks first) |
| F5 | Refresh |
| Backspace or Alt+↑ | Up one level |
| Alt+← | Back |
| Ctrl+Plus / Ctrl+Minus / Ctrl+0 | Zoom in / out / 100 % |
| Ctrl+F1 | Collapse or expand the toolbar |
| Esc | Cancel dragging or cutting |

## Limitations

Apple only opens up part of the device over USB:

- Only apps that support **file sharing** can be accessed. Other apps do not appear in the list.
- The **photo library**, iCloud Drive and the general “On My iPad” area are not accessible.
- Whether an app shows the copied files and folders is up to that app.
- **Deleting** is permanent, there is no recycle bin.

## Troubleshooting

<details>
<summary><b>“No iPad/iPhone connected”</b></summary>

1. Unlock the device and confirm “Trust This Computer”.
2. Check that iTunes is installed and start it once.
3. Try another cable and another USB port. Some cables only charge.
4. Restart the PC.
</details>

<details>
<summary><b>My app is missing from the list</b></summary>

Either it does not support file sharing, or you have hidden it. Hidden apps are listed under “More apps”.
</details>

<details>
<summary><b>The copied file does not appear in the app on the device</b></summary>

Close the app on the device and open it again. Some apps only look for new files when they start, or do not support the format.
</details>

<details>
<summary><b>Two devices at the same time</b></summary>

Use the gear → “Switch to the other device”.
</details>

## Privacy

Files are transferred over the USB cable. The app needs no account and does not upload any of your files to the internet. It only creates one settings file next to the exe (`krodosch_transfer_settings.json`). It contains the theme, zoom, language, hidden apps and the identifiers of connected devices, so do not share this file.

## Build it yourself

Requires [Python 3.12](https://www.python.org/downloads/) for Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# run directly
.\.venv\Scripts\python.exe krodosch_transfer.py

# build the portable exe (ends up in dist\)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

| File | Content |
|---|---|
| `krodosch_transfer.py` | the complete app |
| `translations.py` | all texts in all languages, with instructions for adding more |
| `build.ps1` | builds the portable exe |
| `make_icon.py` | creates the app icon |

## Software used

- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0) for access to iPad and iPhone
- [Sun Valley ttk theme](https://github.com/rdbende/Sun-Valley-ttk-theme) (MIT) for the look
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) for drag & drop
- [Pillow](https://python-pillow.org/) (MIT-CMU) for images and icons

## License

[GPL-3.0](LICENSE). You may use, modify and share the app freely. If you share it, the source code must remain available under the same license. The app comes without any warranty.

This is a private project and is not affiliated with Apple or Microsoft. iPad, iPhone and iTunes are trademarks of Apple Inc., Windows is a trademark of Microsoft.
