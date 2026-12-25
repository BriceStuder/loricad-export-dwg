# Le convertisseur DXF vers DWG 2018

`acadrust` 0.6.9 (MPL-2.0) lit le DXF et écrit le DWG. Une ligne en est corrigée (`correctifs/delimitation-image-inversee.patch`) : la délimitation inversée d'une image était toujours écrite « non inversée ».

Pour le recompiler :

1. télécharger <https://crates.io/crates/acadrust/0.6.9> et le décompresser dans `acadrust/`, à côté de ce fichier ;
2. y appliquer la correction : `patch -p1 < ../correctifs/delimitation-image-inversee.patch` ;
3. `cargo build --release`.
