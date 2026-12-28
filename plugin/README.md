# Export DWG

Enregistre une copie du dessin ouvert en **DWG 2018**, le format d'AutoCAD 2018 et des versions suivantes.

- Bouton **Export DWG** de l'onglet **Plugins** du ruban, ou commande `EXPORTDWG` (`EXPORTERDWG`, `DWGOUT`).
- Le dessin ouvert et son fichier ne changent pas : c'est une copie.
- Le DWG est relu et comparé au dessin avant d'être mis en place. En cas d'erreur, un DWG déjà présent reste comme il était.

## La première fois

LoriCAD demande votre accord avant de laisser une extension écrire un fichier. La fenêtre « Une autorisation à donner » vous guide : copiez le chemin affiché, tapez `OP`, onglet **Automatisation**, **Dossiers autorisés**, **Ajouter un dossier...**, collez le chemin, validez. C'est à faire une seule fois.

## À l'ouverture dans AutoCAD

AutoCAD peut annoncer un « Fichier DWG étranger », enregistré par une application non Autodesk. C'est normal : choisissez **Poursuivre l'ouverture du fichier DWG**. La case **Toujours ouvrir les fichiers DWG quelle que soit leur origine** évite de revoir le message.

## Ce qui change dans le DWG

- Les images et les références externes restent des fichiers à part : envoyez-les avec le DWG.
- Les hachures ne suivent plus leur contour, les blocs dynamiques deviennent des blocs simples, et les tableaux perdent leurs fonds et leurs bordures.
- Un champ dans un attribut devient du texte simple, avec la valeur affichée. Un LoriCAD d'avant le 27 décembre 2026 refuse l'export : mettez-le à jour.
- Les réglages propres à LoriCAD (données d'autres extensions, nettoyage des images) ne sont pas repris.

La langue est celle de Windows. Pour imposer l'autre, ajoutez `"langue": "en"` ou `"langue": "fr"` dans `reglages.json`, dans le dossier de données de l'extension.

## English

`EXPORTDWG` (or the **Export DWG** button on the **Plugins** tab) saves a copy of the open drawing as DWG 2018. The first time, a window explains how to approve the plugin's working folder. The DWG is read back and compared with the drawing before it replaces anything. AutoCAD may say that the file was not saved by an Autodesk application: this is expected, go on opening it.

## Licences

Le plugin est sous GPL-3.0-or-later. La conversion repose sur [acadrust](https://github.com/hakanaktt/acadrust) 0.7.0 (MPL-2.0), utilisé tel quel ; le code source du convertisseur est dans `sources/`. Toutes les licences sont dans `licences/`. DWG est un format d'Autodesk ; ce plugin n'est ni fait ni approuvé par Autodesk.
