# Export DWG, a plugin for LoriCAD

[Français](#français)

Saves a copy of the drawing open in [LoriCAD](https://github.com/OpenEngineeringSoftware/LoriCAD) as **DWG 2018**, the format of AutoCAD 2018 and later.

- One command, `EXPORTDWG` (also `DWGOUT`), and a button on the **Plugins** ribbon tab.
- The open drawing and its own file do not change: the DWG is a copy.
- The DWG is read back and compared with the drawing before it is put in place. If anything goes wrong, a DWG that was already there stays as it was.
- After the export, the plugin lists what was not kept.
- The plugin works on your computer only: it sends nothing over the network.

This is an independent project. It is not made or approved by Autodesk, and it is not part of LoriCAD. AutoCAD and DWG are trademarks of Autodesk, Inc.

## What you need

- **Windows** (64-bit). Nothing has been compiled or tried on Linux yet.
- **A LoriCAD that has plugins.** The latest release when this was written, 0.5.0, has none: for now you need LoriCAD built from its `main` branch, of 21 December 2026 or later.

AutoCAD is not needed to export.

## Install

1. Get `Export-DWG-<version>.lcplugin`. To check it, compare the output of `Get-FileHash <file>` in PowerShell with the SHA-256 given with the release.
2. In LoriCAD, open **Settings > Plugins**, choose **Install...**, then **From file...**, and pick the package.
3. Switch **Export DWG** on and click **OK**.

The package contains a small program, `convertisseur-dwg.exe`, which is **not signed**. An antivirus may distrust it or set it aside; the plugin then says that the converter is missing. You can also [build it yourself](#build-it-yourself).

### The first time: approve one folder

LoriCAD asks for your approval before a plugin writes files. The first export opens a window that explains what to do: copy the path it shows, then add it in **Settings > Automation > Approved folders**. You do this once. The folder only holds the temporary files of the export.

## Opening the DWG in AutoCAD

AutoCAD may say that the file was saved by an application that was not developed or licensed by Autodesk. **This is expected**: choose to continue opening it. A check box in that message stops it from coming back.

## What the DWG does not keep

- Hatches no longer follow their boundary when it changes.
- Dynamic blocks become ordinary blocks, in the shape they have now.
- Tables lose their fills, borders and number formats.
- Multileader arrowheads become closed filled ones, and linear dimensions with a jog line become plain lines and text.
- Image clean-up and the data other plugins attach to objects are not carried over.
- Images and external references stay separate files: send them with the DWG.
- A data field in an attribute becomes plain text, with the value it shows. LoriCAD builds from before 27 December 2026 refuse to export such a drawing: update LoriCAD, or replace the field with text first.

The drawing goes through LoriCAD's own DXF export, so what that export leaves out is missing here too. This plugin writes copies; it does not save changes back into a DWG you opened.

## How it works, and how it was checked

LoriCAD writes a temporary DXF, and a small Rust program turns it into a DWG with [acadrust](https://github.com/hakanaktt/acadrust), by Hakan AK, which does the hard part of the work. The program then reads the DWG back, compares it with the drawing and moves it into place.

The drawings used for the tests were opened in AutoCAD 2018 and in AutoCAD LT 2027: `AUDIT` finds 0 errors. That is a limited set of drawings, not a guarantee. If one of yours goes wrong, please open an issue, and attach the drawing only if you may share it publicly.

## Build it yourself

You need [Rust](https://rustup.rs/) (the 1.0.0 package was built with 1.101.0), the Visual Studio C++ build tools and Python 3.10 or later.

```powershell
python outils\sources.py
cd convertisseur
cargo fetch --locked
cargo build --release --locked
cargo test --release --locked
cd ..\tests
python -m unittest test_convertisseur test_parcours
cd ..
python outils\fabrique.py
```

`sources.py` downloads acadrust from crates.io and one Python file from LoriCAD, checks both against a SHA-256 written in the script, and applies the correction in `convertisseur/correctifs/`. The package is made in `dist/`.

The code, its comments and [DEVELOPPEMENT.md](DEVELOPPEMENT.md) are in French. Issues are welcome in English or French.

## Use of AI

I am an AutoCAD trainer, not a developer. **Claude, an AI model by Anthropic, wrote the code, the tests and most of this text.** I decided what the plugin should do and tried it in LoriCAD and AutoCAD. Commits name Claude as co-author.

## Licences

- The plugin and its converter: [GPL-3.0-or-later](LICENSE).
- acadrust 0.6.9: [MPL-2.0](https://www.mozilla.org/MPL/2.0/), with one correction. acadrust itself is not in this repository. The correction, [delimitation-image-inversee.patch](convertisseur/correctifs/delimitation-image-inversee.patch), changes a file of acadrust and is under MPL-2.0 like it.
- `secours/loricad/`, in the package only: LoriCAD's Python module, GPL-3.0-or-later.

The package holds the licence texts of the libraries in the converter, in `licences/`, and the converter's source code, in `sources/`.

---

## Français

Enregistre une copie du dessin ouvert dans [LoriCAD](https://github.com/OpenEngineeringSoftware/LoriCAD) en **DWG 2018**, le format d'AutoCAD 2018 et des versions suivantes.

- Commande `EXPORTDWG` (ou `EXPORTERDWG`), ou bouton **Export DWG** de l'onglet **Plugins**.
- Le dessin ouvert et son fichier ne changent pas : le DWG est une copie.
- Le DWG est relu et comparé au dessin avant d'être mis en place. En cas d'erreur, un DWG déjà présent reste comme il était.
- L'extension travaille sur votre ordinateur seulement : elle n'envoie rien sur le réseau.

Ce projet est indépendant : il n'est ni fait ni approuvé par Autodesk, et il ne fait pas partie de LoriCAD.

**Ce qu'il faut.** Windows 64 bits, et un LoriCAD qui accepte les extensions. La version 0.5.0, la dernière publiée au moment où ces lignes sont écrites, ne les a pas encore : il faut pour l'instant un LoriCAD compilé depuis sa branche `main`, du 21 décembre 2026 ou plus récent.

**Installer.** Dans LoriCAD, tapez `OP`, onglet **Plugins**, **Install...**, **From file...**, choisissez le paquet `.lcplugin`, mettez l'interrupteur d'**Export DWG** sur marche, puis **OK**. Le programme de conversion contenu dans le paquet n'est **pas signé** : un antivirus peut s'en méfier.

**La première fois**, une fenêtre vous guide pour autoriser le dossier de travail de l'extension (`OP`, onglet **Automatisation**, **Dossiers autorisés**). C'est à faire une seule fois.

**Dans AutoCAD**, un message peut annoncer un « Fichier DWG étranger ». **C'est normal** : choisissez **Poursuivre l'ouverture du fichier DWG**.

**Ce que le DWG ne garde pas.** Les hachures ne suivent plus leur contour, les blocs dynamiques deviennent des blocs simples, les tableaux perdent leurs fonds, leurs bordures et leurs formats de nombres. Les images et les références externes restent des fichiers à part, à envoyer avec le DWG. Un champ dans un attribut devient du texte simple, avec la valeur affichée (un LoriCAD d'avant le 27 décembre 2026 refuse l'export : mettez-le à jour). Après chaque export, l'extension dit ce qui a changé.

**Usage de l'IA.** Je suis formateur AutoCAD, pas développeur. **Claude, l'IA d'Anthropic, a écrit le code, les tests et l'essentiel de ce texte.** J'ai décidé de ce que l'extension devait faire et je l'ai essayée dans LoriCAD et dans AutoCAD.

**Licences.** GPL-3.0-or-later ; la conversion repose sur [acadrust](https://github.com/hakanaktt/acadrust) (MPL-2.0), avec une correction. Mode d'emploi complet : [plugin/README.md](plugin/README.md).
