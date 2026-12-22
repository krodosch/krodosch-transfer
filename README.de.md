<p align="center">
  <img src="icon.png" width="112" alt="App-Symbol">
</p>

<h1 align="center">krodosch-transfer</h1>

<p align="center"><b>USB file transfer for iPad and iPhone</b></p>

<p align="center">
  Dateien und ganze Ordner per USB-Kabel zwischen Windows-PC und iPad/iPhone kopieren.<br>
  Ohne Cloud, ohne Konto, ohne App auf dem Gerät.
</p>

<p align="center">
  <a href="README.md"><img src="docs/flags/en.png" height="14" alt=""> English</a> ·
  <b><img src="docs/flags/de.png" height="14" alt=""> Deutsch</b> ·
  <a href="README.es.md"><img src="docs/flags/es.png" height="14" alt=""> Español</a> ·
  <a href="README.fr.md"><img src="docs/flags/fr.png" height="14" alt=""> Français</a>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Neueste Version herunterladen</b></a> ·
  <a href="#installation">Installation</a> ·
  <a href="#bedienung">Bedienung</a> ·
  <a href="#hilfe-bei-problemen">Hilfe</a>
</p>

![Hauptfenster mit App-Liste links und Dateien rechts](docs/screenshots/de/main-light.png)

*Alle Screenshots zeigen Beispieldaten.*

## Was die App kann

- **In beide Richtungen kopieren:** einzelne Dateien oder komplette Ordner mit allen Unterordnern
- **Drag & Drop** aus dem Windows Explorer
- **Warteschlange** mit Fortschritt, Tempo und Restzeit. Währenddessen kannst du weiterarbeiten, Dateien nachlegen oder einzelne abbrechen
- **Auf dem Gerät aufräumen:** verschieben, kopieren, umbenennen, löschen, Ordner anlegen
- **Von App zu App kopieren**, zum Beispiel von einem Videoplayer in einen anderen
- **Suchen und sortieren** nach Name, Datum, Typ und Größe
- **Automatische Erkennung** beim An- und Abstecken
- **App-Liste nach Wunsch:** unwichtige Apps ausblenden, eine Standard-App festlegen
- **Helles und dunkles Design**, Zoom von 70 bis 200 %
- **Vier Sprachen:** Deutsch, Englisch, Spanisch und Französisch, jederzeit umschaltbar
- **Portabel:** eine einzige Exe-Datei, keine Installation

### Schutz vor Datenverlust

- Eine vorhandene Datei wird erst ersetzt, wenn die neue vollständig angekommen ist. Brichst du ab, bleibt das Original erhalten.
- Nach jeder Übertragung wird geprüft, ob die Dateigröße stimmt.
- Passt etwas nicht mehr auf das Gerät, warnt die App vorher.

## Voraussetzungen

| | |
|---|---|
| **PC** | Windows (getestet mit Windows 11, 64 Bit) |
| **Gerät** | iPad oder iPhone (getestet mit iPadOS und iOS 27.3.1) |
| **Kabel** | USB-Kabel, das Daten überträgt, nicht nur lädt |
| **Treiber** | **iTunes** von Apple, siehe Schritt 1 |
| **Auf dem Gerät** | mindestens eine App mit Dateifreigabe, zum Beispiel VLC |

## Installation

### 1. iTunes installieren

Windows erkennt ein iPad oder iPhone erst mit dem Treiber von Apple richtig. Er kommt mit iTunes.

1. **[iTunes im Microsoft Store](https://apps.microsoft.com/detail/9PB2MZ1ZMB1S)** öffnen und installieren.
2. iTunes **einmal starten** und die Bedingungen von Apple bestätigen. Eine Anmeldung ist nicht nötig.

Danach kannst du iTunes schließen. Zum Kopieren wird es nicht gebraucht, es muss nur installiert bleiben.

> Die neuere App [„Apple-Geräte“](https://apps.microsoft.com/detail/9NP83LWLPZ9K) bringt ebenfalls einen Treiber mit und sollte auch funktionieren. Getestet ist bisher nur iTunes.

### 2. krodosch-transfer herunterladen

1. Auf der [Release-Seite](../../releases/latest) die Datei **`krodosch-transfer.exe`** herunterladen.
2. Die Datei in einen eigenen Ordner legen, zum Beispiel `Dokumente\krodosch-transfer`. Die App speichert ihre Einstellungen neben der Exe.
3. Per Doppelklick starten. Der erste Start dauert einige Sekunden.

> **Windows warnt beim ersten Start?** Die Exe ist nicht digital signiert, deshalb kann „Der Computer wurde durch Windows geschützt“ erscheinen. Lade die Datei nur von dieser Seite herunter. Mit **Weitere Informationen → Trotzdem ausführen** startest du sie. Wer das nicht möchte, kann die App [selbst bauen](#selbst-bauen).

### 3. Gerät verbinden

1. iPad oder iPhone per USB anschließen und **entsperren**.
2. Auf dem Gerät **„Diesem Computer vertrauen“** bestätigen und den Gerätecode eingeben.
3. Die App verbindet sich von selbst.

## Bedienung

### Dateien und Ordner aufs Gerät kopieren

Links die App auswählen, in die kopiert werden soll. Dann Dateien oder Ordner aus dem Explorer ins Fenster ziehen, oder oben auf **Dateien auf iPad/iPhone** beziehungsweise **Ordner auf iPad/iPhone** klicken.

![Ablagefläche beim Hineinziehen](docs/screenshots/de/drop.png)

Unten siehst du den Fortschritt. Über das ✕ brichst du einzelne Dateien ab.

![Warteschlange mit Fortschritt und Restzeit](docs/screenshots/de/transfers.png)

Gibt es eine Datei schon, entscheidest du, was passiert:

![Dialog bei vorhandener Datei](docs/screenshots/de/conflict.png)

### Dateien auf den PC holen

Dateien oder Ordner markieren, **Auf PC speichern** klicken und den Zielordner wählen.

### Auf dem Gerät verschieben und kopieren

Markierte Einträge auf einen Ordner ziehen, oder oben auf die Pfadleiste, um sie aus einem Unterordner herauszuholen.

![Zwei Dateien werden in einen Ordner gezogen](docs/screenshots/de/move.png)

Oder über das Rechtsklick-Menü ausschneiden, kopieren und einfügen:

![Kontextmenü mit hervorgehobenem Einfügen](docs/screenshots/de/context-menu.png)

- **Verschieben** geht sofort, aber nur innerhalb einer App.
- **Kopieren** geht auch von einer App in eine andere. Die Daten laufen dabei über den PC, bei großen Dateien dauert das etwas.

### Ansicht anpassen

Die Leiste oben klappst du mit dem kleinen Pfeil oder **Strg+F1** ein und aus. Über das Zahnrad wählst du helles oder dunkles Design.

| Eingeklappte Leiste | Dunkles Design |
|---|---|
| ![Eingeklappte Leiste](docs/screenshots/de/toolbar-collapsed.png) | ![Dunkles Design](docs/screenshots/de/main-dark.png) |

### Sprache umstellen

Die App startet in der Sprache von Windows, sonst auf Englisch. Umstellen geht oben rechts über die **Flagge**. Jede Sprache steht dort mit Flagge und in ihrem eigenen Namen, so findest du auch aus einer fremden Sprache wieder zurück. Laufende Übertragungen gehen dabei weiter.

![Sprachauswahl mit Flaggen](docs/screenshots/de/languages.png)

> Englisch, Spanisch und Französisch sind noch nicht von Muttersprachlern geprüft. Verbesserungen sind willkommen: als [Issue](../../issues) oder direkt in [`translations.py`](translations.py).

### App-Liste anpassen

Per Rechtsklick auf eine App in der Liste kannst du sie ausblenden oder als Standard-App festlegen.

### Tastenkürzel

| Taste | Wirkung |
|---|---|
| Strg+X / Strg+C / Strg+V | Ausschneiden / Kopieren / Einfügen |
| Strg+A | Alles auswählen |
| Strg+F | Suchen |
| F2 | Umbenennen |
| Entf | Löschen (mit Rückfrage) |
| F5 | Aktualisieren |
| Rücktaste oder Alt+↑ | Eine Ebene höher |
| Alt+← | Zurück |
| Strg+Plus / Strg+Minus / Strg+0 | Zoom größer / kleiner / 100 % |
| Strg+F1 | Leiste ein- und ausklappen |
| Esc | Ziehen oder Ausschneiden abbrechen |

## Was nicht geht

Apple gibt per USB nur einen Teil des Geräts frei. Deshalb gilt:

- Erreichbar sind nur Apps, die die **Dateifreigabe** unterstützen. Andere Apps erscheinen nicht in der Liste.
- Die **Fotos-Mediathek**, iCloud Drive und der allgemeine Bereich „Auf meinem iPad“ sind nicht zugänglich.
- Ob eine App kopierte Dateien und Ordner anzeigt, entscheidet die App selbst.
- **Löschen** ist endgültig, einen Papierkorb gibt es nicht.

## Hilfe bei Problemen

<details>
<summary><b>„Kein iPad/iPhone verbunden“</b></summary>

1. Gerät entsperren und „Diesem Computer vertrauen“ bestätigen.
2. Prüfen, ob iTunes installiert ist, und es einmal starten.
3. Anderes Kabel und anderen USB-Anschluss versuchen. Manche Kabel laden nur.
4. PC neu starten.
</details>

<details>
<summary><b>Meine App fehlt in der Liste</b></summary>

Entweder unterstützt sie die Dateifreigabe nicht, oder du hast sie ausgeblendet. Ausgeblendete Apps stehen unter „Weitere Apps“.
</details>

<details>
<summary><b>Die kopierte Datei erscheint nicht in der App auf dem Gerät</b></summary>

App auf dem Gerät schließen und neu öffnen. Manche Apps lesen neue Dateien nur beim Start ein oder unterstützen das Format nicht.
</details>

<details>
<summary><b>Zwei Geräte gleichzeitig</b></summary>

Über das Zahnrad → „Zum anderen Gerät wechseln“.
</details>

## Datenschutz

Die Übertragung läuft über das USB-Kabel. Die App braucht kein Konto und lädt keine deiner Dateien ins Internet. Neben der Exe legt sie nur eine Einstellungsdatei an (`krodosch_transfer_settings.json`). Darin stehen Design, Zoom, Sprache, ausgeblendete Apps und die Kennung verbundener Geräte. Gib diese Datei deshalb nicht weiter.

## Selbst bauen

Benötigt [Python 3.12](https://www.python.org/downloads/) für Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# direkt starten
.\.venv\Scripts\python.exe krodosch_transfer.py

# portable Exe bauen (landet in dist\)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

| Datei | Inhalt |
|---|---|
| `krodosch_transfer.py` | die komplette App |
| `translations.py` | alle Texte in allen Sprachen, mit Anleitung für weitere Sprachen |
| `build.ps1` | baut die portable Exe |
| `make_icon.py` | erzeugt das App-Symbol |

## Verwendete Software

- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0) für den Zugriff auf iPad und iPhone
- [Sun Valley ttk theme](https://github.com/rdbende/Sun-Valley-ttk-theme) (MIT) für das Design
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) für Drag & Drop
- [Pillow](https://python-pillow.org/) (MIT-CMU) für Bilder und Symbole

## Lizenz

[GPL-3.0](LICENSE). Du darfst die App frei nutzen, verändern und weitergeben. Gibst du sie weiter, muss der Quelltext unter derselben Lizenz verfügbar bleiben. Die Nutzung erfolgt ohne Gewähr.

Dies ist ein privates Projekt. Es steht in keiner Verbindung zu Apple oder Microsoft. iPad, iPhone und iTunes sind Marken von Apple Inc., Windows ist eine Marke von Microsoft.
