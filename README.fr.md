<p align="center">
  <img src="icon.png" width="112" alt="Icône de l’app">
</p>

<h1 align="center">krodosch-transfer</h1>

<p align="center"><b>USB file transfer for iPad and iPhone</b></p>

<p align="center">
  Copiez des fichiers et des dossiers entiers entre un PC Windows et un iPad/iPhone par câble USB.<br>
  Sans cloud, sans compte, sans app à installer sur l’appareil.
</p>

<p align="center">
  <a href="README.md"><img src="docs/flags/en.png" height="14" alt=""> English</a> ·
  <a href="README.de.md"><img src="docs/flags/de.png" height="14" alt=""> Deutsch</a> ·
  <a href="README.es.md"><img src="docs/flags/es.png" height="14" alt=""> Español</a> ·
  <b><img src="docs/flags/fr.png" height="14" alt=""> Français</b>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Télécharger la dernière version</b></a> ·
  <a href="#installation">Installation</a> ·
  <a href="#utilisation">Utilisation</a> ·
  <a href="#dépannage">Dépannage</a>
</p>

![Fenêtre principale avec la liste des apps à gauche et les fichiers à droite](docs/screenshots/fr/main-light.png)

*Toutes les captures d’écran montrent des données fictives.*

## Fonctionnalités

- **Copier dans les deux sens :** des fichiers seuls ou des dossiers entiers avec tous leurs sous-dossiers
- **Glisser-déposer** depuis l’Explorateur Windows
- **File d’attente** avec progression, vitesse et temps restant. Pendant ce temps, vous pouvez continuer à travailler, ajouter des fichiers ou en annuler
- **Ranger l’appareil :** déplacer, copier, renommer, supprimer, créer des dossiers
- **Copier d’une app à l’autre**, par exemple d’un lecteur vidéo à un autre
- **Rechercher et trier** par nom, date, type et taille
- **Détection automatique** au branchement et au débranchement
- **Liste d’apps personnalisée :** masquez les apps inutiles et choisissez une app par défaut
- **Thème clair et sombre**, zoom de 70 à 200 %
- **Quatre langues :** français, anglais, allemand et espagnol, modifiables à tout moment
- **Portable :** un seul fichier exe, aucune installation

### Protection contre la perte de données

- Un fichier existant n’est remplacé qu’une fois le nouveau arrivé en entier. Si vous annulez, l’original est conservé.
- Après chaque transfert, l’app vérifie que la taille du fichier est correcte.
- Si l’espace sur l’appareil ne suffit pas, l’app vous prévient avant.

## Configuration requise

| | |
|---|---|
| **PC** | Windows (testé avec Windows 11, 64 bits) |
| **Appareil** | iPad ou iPhone (testé avec iPadOS et iOS 27.3.1) |
| **Câble** | un câble USB qui transfère les données, pas seulement la charge |
| **Pilote** | **iTunes** d’Apple, voir l’étape 1 |
| **Sur l’appareil** | au moins une app avec partage de fichiers, par exemple VLC |

## Installation

### 1. Installer iTunes

Windows ne reconnaît correctement un iPad ou un iPhone qu’avec le pilote d’Apple, fourni avec iTunes.

1. Ouvrez **[iTunes dans le Microsoft Store](https://apps.microsoft.com/detail/9PB2MZ1ZMB1S)** et installez-le.
2. **Lancez iTunes une fois** et acceptez les conditions d’Apple. Il n’est pas nécessaire de se connecter.

Vous pouvez ensuite fermer iTunes. Il ne sert pas à la copie, il doit seulement rester installé.

> L’app plus récente [Appareils Apple](https://apps.microsoft.com/detail/9NP83LWLPZ9K) contient aussi un pilote et devrait convenir. Seul iTunes a été testé jusqu’à présent.

### 2. Télécharger krodosch-transfer

1. Téléchargez **`krodosch-transfer.exe`** depuis la [page des versions](../../releases/latest).
2. Placez le fichier dans un dossier à part, par exemple `Documents\krodosch-transfer`. L’app enregistre ses réglages à côté de l’exe.
3. Double-cliquez pour la lancer. Le premier démarrage prend quelques secondes.

> **Windows affiche un avertissement au premier démarrage ?** L’exe n’est pas signé numériquement, le message « Windows a protégé votre ordinateur » peut donc apparaître. Téléchargez le fichier uniquement depuis cette page. **Informations complémentaires → Exécuter quand même** permet de le lancer. Sinon, vous pouvez [compiler l’app vous-même](#compiler-lapp).

### 3. Connecter l’appareil

1. Branchez l’iPad ou l’iPhone en USB et **déverrouillez-le**.
2. Confirmez **« Se fier à cet ordinateur »** sur l’appareil et saisissez le code.
3. L’app se connecte d’elle-même.

## Utilisation

### Copier des fichiers et des dossiers sur l’appareil

À gauche, sélectionnez l’app de destination. Faites ensuite glisser des fichiers ou des dossiers depuis l’Explorateur dans la fenêtre, ou cliquez en haut sur **Fichiers vers iPad/iPhone** ou **Dossier vers iPad/iPhone**.

![Zone de dépôt des fichiers](docs/screenshots/fr/drop.png)

La progression s’affiche en bas. Le ✕ permet d’annuler un fichier.

![File d’attente avec progression et temps restant](docs/screenshots/fr/transfers.png)

Si un fichier existe déjà, c’est vous qui décidez :

![Boîte de dialogue pour un fichier existant](docs/screenshots/fr/conflict.png)

### Copier des fichiers sur le PC

Sélectionnez des fichiers ou des dossiers, cliquez sur **Enregistrer sur le PC** et choisissez le dossier de destination.

### Déplacer et copier sur l’appareil

Faites glisser les éléments sélectionnés sur un dossier, ou sur la barre de chemin en haut pour les sortir d’un sous-dossier.

![Deux fichiers glissés dans un dossier](docs/screenshots/fr/move.png)

Vous pouvez aussi couper, copier et coller avec le menu du clic droit :

![Menu contextuel avec Coller mis en évidence](docs/screenshots/fr/context-menu.png)

- **Déplacer** est immédiat, mais seulement au sein d’une même app.
- **Copier** fonctionne aussi d’une app à l’autre. Les données passent par le PC, les gros fichiers prennent donc un peu de temps.

### Changer de langue

L’app démarre dans la langue de Windows ou, si elle n’est pas disponible, en anglais. Pour en changer, cliquez sur le **drapeau** en haut à droite. Chaque langue est affichée avec son drapeau et son propre nom, vous retrouvez donc toujours la vôtre. Les transferts en cours continuent.

![Menu des langues avec drapeaux](docs/screenshots/fr/languages.png)

> Les textes en français, anglais et espagnol, y compris cette page, n’ont pas encore été relus par des locuteurs natifs. Les corrections sont les bienvenues : ouvrez une [issue](../../issues) ou modifiez [`translations.py`](translations.py).

### Adapter l’affichage

La barre du haut se réduit et se développe avec la petite flèche ou **Ctrl+F1**. La roue dentée permet de choisir le thème clair ou sombre.

| Barre réduite | Thème sombre |
|---|---|
| ![Barre réduite](docs/screenshots/fr/toolbar-collapsed.png) | ![Thème sombre](docs/screenshots/fr/main-dark.png) |

Faites un clic droit sur une app de la liste pour la masquer ou la définir par défaut.

### Raccourcis clavier

| Touche | Action |
|---|---|
| Ctrl+X / Ctrl+C / Ctrl+V | Couper / copier / coller |
| Ctrl+A | Tout sélectionner |
| Ctrl+F | Rechercher |
| F2 | Renommer |
| Suppr | Supprimer (avec confirmation) |
| F5 | Actualiser |
| Retour arrière ou Alt+↑ | Remonter d’un niveau |
| Alt+← | Retour |
| Ctrl+Plus / Ctrl+Moins / Ctrl+0 | Agrandir / réduire / zoom à 100 % |
| Ctrl+F1 | Réduire ou développer la barre |
| Échap | Annuler le glissement ou la coupe |

## Limites

Apple n’ouvre qu’une partie de l’appareil par USB :

- Seules les apps qui prennent en charge le **partage de fichiers** sont accessibles. Les autres n’apparaissent pas dans la liste.
- La **photothèque**, iCloud Drive et l’espace général « Sur mon iPad » ne sont pas accessibles.
- C’est chaque app qui décide d’afficher ou non les fichiers et dossiers copiés.
- La **suppression** est définitive, il n’y a pas de corbeille.

## Dépannage

<details>
<summary><b>« Aucun iPad/iPhone connecté »</b></summary>

1. Déverrouillez l’appareil et confirmez « Se fier à cet ordinateur ».
2. Vérifiez qu’iTunes est installé et lancez-le une fois.
3. Essayez un autre câble et un autre port USB. Certains câbles ne font que charger.
4. Redémarrez le PC.
</details>

<details>
<summary><b>Mon app n’est pas dans la liste</b></summary>

Soit elle ne prend pas en charge le partage de fichiers, soit vous l’avez masquée. Les apps masquées se trouvent sous « Autres apps ».
</details>

<details>
<summary><b>Le fichier copié n’apparaît pas dans l’app sur l’appareil</b></summary>

Fermez l’app sur l’appareil et rouvrez-la. Certaines apps ne cherchent les nouveaux fichiers qu’au démarrage ou ne prennent pas en charge le format.
</details>

<details>
<summary><b>Deux appareils en même temps</b></summary>

Roue dentée → « Passer à l’autre appareil ».
</details>

## Confidentialité

Les fichiers sont transférés par le câble USB. L’app ne nécessite aucun compte et n’envoie aucun de vos fichiers sur internet. Elle crée seulement un fichier de réglages à côté de l’exe (`krodosch_transfer_settings.json`). Il contient le thème, le zoom, la langue, les apps masquées et les identifiants des appareils connectés : ne le partagez donc pas.

## Compiler l’app

Nécessite [Python 3.12](https://www.python.org/downloads/) pour Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# lancer directement
.\.venv\Scripts\python.exe krodosch_transfer.py

# créer l'exe portable (dans dist\)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

| Fichier | Contenu |
|---|---|
| `krodosch_transfer.py` | l’app complète |
| `translations.py` | tous les textes dans toutes les langues, avec un guide pour en ajouter |
| `build.ps1` | crée l’exe portable |
| `make_icon.py` | génère l’icône de l’app |

## Logiciels utilisés

- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0) pour l’accès à l’iPad et à l’iPhone
- [Sun Valley ttk theme](https://github.com/rdbende/Sun-Valley-ttk-theme) (MIT) pour l’apparence
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) pour le glisser-déposer
- [Pillow](https://python-pillow.org/) (MIT-CMU) pour les images et les icônes

## Licence

[GPL-3.0](LICENSE). Vous pouvez utiliser, modifier et partager l’app librement. Si vous la partagez, le code source doit rester disponible sous la même licence. L’app est fournie sans aucune garantie.

Ceci est un projet privé, sans lien avec Apple ni Microsoft. iPad, iPhone et iTunes sont des marques d’Apple Inc., Windows est une marque de Microsoft.
