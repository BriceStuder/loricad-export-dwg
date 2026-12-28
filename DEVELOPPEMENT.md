# Plugin Export DWG : notes de développement

Le mode d'emploi est dans `plugin/README.md`, l'accueil du dépôt dans `README.md`.

## Le chemin

`EXPORTDWG` → LoriCAD écrit un DXF provisoire (`files.export`) → boîte « Enregistrer sous » → `convertisseur-dwg.exe` lit le DXF, fabrique le DWG 2018 en mémoire, le relit, le compare, puis le met en place par renommage → compte rendu.

| Dossier | Contenu |
|---|---|
| `plugin/` | la partie Python : `main.py` (liaison avec LoriCAD), `parcours.py` (déroulement), `windows.py` (boîte, presse-papiers, langue), `textes.py` (français et anglais) |
| `convertisseur/` | le programme Rust ; `correctifs/` contient la correction d'acadrust, et `acadrust/` ses sources, que `sources.py` télécharge |
| `tests/` | `python -m unittest test_convertisseur test_parcours` (faux LoriCAD, vrai convertisseur) |
| `outils/` | `sources.py` prépare les sources, `fabrique.py` fait le paquet, `controle-autocad.ps1` contrôle des DWG dans AutoCAD sans fenêtre, `icone.ps1` dessine l'icône |
| `sdk/`, `dist/` | hors du dépôt : le module `loricad` téléchargé, et le paquet `.lcplugin` |

## Refaire le paquet

Depuis la racine du dépôt :

```powershell
python outils\sources.py
cd convertisseur; cargo fetch --locked; cargo build --release --locked; cargo test --release --locked; cd ..
cd tests; python -m unittest test_convertisseur test_parcours; cd ..
python outils\fabrique.py
```

`sources.py` ne fait rien de plus la fois suivante, tant que la version et les corrections ne changent pas. Il télécharge :

- **acadrust**, le paquet publié sur crates.io, comparé à sa somme SHA-256 puis corrigé. Il n'est pas dans le dépôt : la seule différence avec l'original est donc lisible dans `convertisseur/correctifs/` ;
- **le module `loricad`**, pris dans LoriCAD à un commit précis. C'est une copie de secours, pour un LoriCAD compilé soi-même qui n'a pas `sdk/` à côté de lui. Pour essayer celui d'un LoriCAD voisin : `python outils\fabrique.py <LoriCAD>\sdk\python`.

`cargo fetch` est nécessaire sur un PC neuf : `fabrique.py` travaille hors ligne et relit la liste de toutes les bibliothèques, y compris celles des autres systèmes.

`fabrique.py` prend les licences de Rust dans la documentation de `rustfmt` : ce composant doit être installé.

## Sur GitHub

- **`check`**, à chaque envoi, sous Windows : mise en forme, clippy, tests Rust et Python, puis le paquet, que l'on peut télécharger depuis la page de l'exécution.
- **`release`**, quand on envoie une étiquette `v1.2.3` : mêmes contrôles, puis une version **en brouillon** avec le paquet et sa somme SHA-256. Elle s'arrête si l'étiquette, `plugin.toml`, `Cargo.toml` et `CHANGELOG.md` ne disent pas la même version, ou si le titre du `CHANGELOG.md` n'a pas de date.

Avant de publier le brouillon, installer **ce paquet-là** dans LoriCAD et ouvrir quelques DWG dans AutoCAD. Les actions utilisées sont fixées à un commit précis, et Rust à une version : les changer volontairement.

## Ce que le convertisseur répare

Dans le DXF de LoriCAD (défauts présents dans `main` en décembre 2026, tous corrigés depuis le 27 ; les réparations restent pour les versions plus anciennes) :

- **accents codés** `\U+00E9` des DXF 2007 et plus ([LoriCAD#758](https://github.com/OpenEngineeringSoftware/LoriCAD/pull/758)) ;
- **images tournées** vides dans AutoCAD (corrigé par [LoriCAD#756](https://github.com/OpenEngineeringSoftware/LoriCAD/pull/756)) ;
- **identifiants en double** : les objets qui dessinent les cotes et les tableaux prennent celui d'une fenêtre de présentation quand celle-ci est l'objet 0 du dessin ([LoriCAD#762](https://github.com/OpenEngineeringSoftware/LoriCAD/pull/762)). AutoCAD refuse ce DXF.

Il signale, sans pouvoir les réparer, les **textes justifiés** dont le DXF répète le point de justification (LoriCAD#758).

Dans acadrust 0.6.9 :

- **délimitation inversée d'une image** : lue dans le DXF, mais toujours écrite « non inversée » dans le DWG. C'est la ligne corrigée par `correctifs/delimitation-image-inversee.patch`. La branche `main` d'acadrust l'a corrigée le 24 décembre 2026 (commit a50330c5) : la version suivante devrait rendre le correctif inutile. Le convertisseur relève aussi cette délimitation lui-même (`releve.rs`), ce qui fait double emploi avec la lecture de la 0.6.9 sans rien changer au résultat ;
- **référence externe déchargée** : non lue dans le DXF.

Les chemins des images et des xrefs sont recalculés depuis le dossier **réel** du DXF (AppData peut être redirigé).

## Mettre acadrust à jour

Une relecture par acadrust ne suffit pas : elle ne voit pas ce qu'AutoCAD refuse. Chaque nouvelle version se contrôle donc dans un vrai AutoCAD, sur un PC : GitHub n'en a pas.

1. **Lire ce qui change** dans le `CHANGELOG.md` d'acadrust, et vérifier que la licence est toujours la MPL-2.0.
2. **Changer la version** à trois endroits : `ACADRUST` et `ACADRUST_SHA256` dans `outils/sources.py`, la ligne `acadrust` de `convertisseur/Cargo.toml`, et les textes qui la citent (`git grep` sur l'ancien numéro). La somme est le champ `cksum` de la version dans <https://index.crates.io/ac/ad/acadrust>.
3. **Rejouer la correction** : `python outils\sources.py`. Si le script dit que le correctif ne correspond plus, regarder le code : si acadrust a corrigé le défaut, supprimer le `.patch` ; sinon, refaire le correctif sur le nouveau code. Un correctif supprimé l'est aussi des textes et de `convertisseur/LISEZMOI.md`.
4. **Mettre `Cargo.lock` à jour** : `cargo update -p acadrust` dans `convertisseur/`, puis relire ce qui a bougé et les licences des bibliothèques nouvelles.
5. **Tests** : Rust et Python, comme ci-dessus.
6. **Contrôle dans AutoCAD**, sur tous les dessins d'essai :
   - convertir chaque DXF, et mettre `nom.dxf` et `nom.dwg` côte à côte dans un dossier ;
   - `powershell -File outils\controle-autocad.ps1 -Dossier <dossier>` : `AUDIT` doit trouver 0 erreur partout, et les tracés du DXF et du DWG doivent se ressembler (« differents » proche de 0, comme avec la version précédente) ;
   - pour les dessins avec xrefs, ajouter `-Ensemble 1` : deux AutoCAD qui ouvrent la même xref en même temps se gênent.
7. **Essai à la main**, avec le nouveau paquet installé dans LoriCAD, puis le DWG ouvert dans la vraie fenêtre d'AutoCAD : accents, cotes et hachures, fenêtres de présentation, images (tournée, découpée, délimitation inversée), xrefs, `ATTEDIT` et double-clic sur un bloc à attributs, export sur un DWG déjà ouvert dans AutoCAD, enregistrement et réouverture dans AutoCAD.
8. **Nouvelle version du plugin** : même numéro dans `plugin/plugin.toml`, `convertisseur/Cargo.toml` et `Cargo.lock`, ce qui change et la date dans `CHANGELOG.md`, puis l'étiquette.

Pour changer le module `loricad`, mettre à jour `LORICAD` et `LORICAD_SHA256` dans `outils/sources.py`.

## Ce qui manque à l'API de LoriCAD

Rien de bloquant. Trois petites demandes possibles :

1. **le dossier du dessin** dans `document.get`, pour un plugin qui a la permission `files` : la boîte s'ouvrirait au bon endroit ;
2. **un dossier de travail autorisé d'office** : l'autorisation de la première fois ne porte que sur le dossier de données du plugin lui-même (`plugin_data/<id>`), que LoriCAD a créé pour lui ;
3. **la langue de l'interface**, dans l'environnement du plugin (`LORICAD_LANGUAGE`).

Un format de plugin dans « Enregistrer sous » rendrait 1 et 2 inutiles.

## Limites connues

- LoriCAD écrit ses propres remarques, en anglais, avant celles du plugin (« Blocks were written as… »). Le plugin ne peut pas les faire taire.
- La boîte propose le dernier dossier utilisé, pas celui du dessin.
- Si le dossier du DWG est désigné par un nom court de Windows (`RUNNER~1`), une image introuvable est annoncée avec un long chemin au lieu de son seul nom. Les images présentes sont bien retrouvées.
- L'exe garde le chemin du dossier cargo du PC qui l'a compilé, donc le nom de son utilisateur Windows : ne pas publier un paquet fabriqué sur un PC personnel.
- Un attribut centré peut être très légèrement décalé si LoriCAD n'a pas la police du dessin.
- Les textes du plugin suivent la langue de Windows, pas celle choisie dans LoriCAD.

## Linux

Le code ne l'interdit pas (chemin saisi dans un formulaire de LoriCAD, `bin/linux-x64/` attendu), mais rien n'a été compilé ni essayé.
