"""Prépare ce que le dépôt ne contient pas, à refaire une fois par clone :

    python outils/sources.py

- ``convertisseur/acadrust/`` : le paquet acadrust publié sur crates.io, avec
  les corrections de ``convertisseur/correctifs/`` ;
- ``sdk/loricad/__init__.py`` : le module Python de LoriCAD, pris à un commit
  précis, dont le paquet contient une copie de secours.

Chaque téléchargement est comparé à la somme SHA-256 écrite ici : un fichier
différent arrête tout. Pour changer de version, voir DEVELOPPEMENT.md."""

import glob
import hashlib
import io
import os
import re
import shutil
import tarfile
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONV = os.path.join(RACINE, "convertisseur")

ACADRUST = "0.6.9"
ACADRUST_SHA256 = "a0dcab7f550953dff02252a0b941a47918142097d50071311135253f0c5fd84f"
LORICAD = "0c024cc37b209ecef441850ac112600bd85c7824"  # main, 2026-12-24
LORICAD_SHA256 = "8171ee44188a1a05fe4bf9cb2e7e1af2abffda78d0d1d74b34c395e6780559d3"


def telecharge(adresse, somme):
    demande = urllib.request.Request(adresse, headers={"User-Agent": "loricad-export-dwg"})
    with urllib.request.urlopen(demande, timeout=60) as reponse:
        contenu = reponse.read()
    trouvee = hashlib.sha256(contenu).hexdigest()
    if trouvee != somme:
        raise SystemExit(f"{adresse}\n  somme attendue : {somme}\n  somme trouvée  : {trouvee}")
    return contenu


def corrige(dossier, correctif):
    """Applique un correctif au format « diff -u ». Le contexte doit se
    retrouver à la ligne près ; les fins de ligne du fichier sont gardées."""
    with open(correctif, encoding="utf-8", newline="") as f:
        lignes = f.read().replace("\r\n", "\n").split("\n")
    fichier, texte, decalage, i = None, [], 0, 0

    def ecris():
        if fichier:
            with open(fichier, "w", encoding="utf-8", newline="") as f:
                f.write(fin.join(texte))

    while i < len(lignes):
        ligne = lignes[i]
        i += 1
        if ligne.startswith("+++ "):
            ecris()
            fichier = os.path.join(dossier, *ligne[4:].split("\t")[0].split("/")[1:])
            with open(fichier, encoding="utf-8", newline="") as f:
                contenu = f.read()
            fin = "\r\n" if "\r\n" in contenu else "\n"
            texte, decalage = contenu.split(fin), 0
        elif ligne.startswith("@@ "):
            debut, avant, apres = (
                int(n or 1) for n in re.match(r"@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@", ligne).groups()
            )
            ancien, nouveau = [], []
            while len(ancien) < avant or len(nouveau) < apres:
                signe, reste = lignes[i][:1], lignes[i][1:]
                i += 1
                if signe != "+":
                    ancien.append(reste)
                if signe != "-":
                    nouveau.append(reste)
            ici = debut - 1 + decalage
            if texte[ici:ici + avant] != ancien:
                raise SystemExit(f"{os.path.basename(correctif)} ne correspond plus à {fichier}, ligne {debut}")
            texte[ici:ici + avant] = nouveau
            decalage += apres - avant
    ecris()


def acadrust():
    ici = os.path.join(CONV, "acadrust")
    correctifs = sorted(glob.glob(os.path.join(CONV, "correctifs", "*.patch")))
    marque = os.path.join(ici, ".prepare")
    empreinte = ACADRUST_SHA256
    for c in correctifs:
        with open(c, "rb") as f:
            empreinte += "\n" + hashlib.sha256(f.read()).hexdigest()
    if os.path.isdir(ici):
        if not os.path.isfile(marque):
            raise SystemExit(f"{ici} n'a pas été fait par ce script : déplacez-le, puis relancez.")
        with open(marque, encoding="utf-8") as f:
            if f.read() == empreinte:
                print(f"acadrust {ACADRUST} : déjà prêt")
                return
    contenu = telecharge(
        f"https://static.crates.io/crates/acadrust/acadrust-{ACADRUST}.crate", ACADRUST_SHA256
    )
    provisoire = ici + ".provisoire"
    shutil.rmtree(provisoire, ignore_errors=True)
    tete = f"acadrust-{ACADRUST}/"
    with tarfile.open(fileobj=io.BytesIO(contenu), mode="r:gz") as archive:
        for membre in archive:
            nom = membre.name
            if not membre.isfile() or not nom.startswith(tete) or ".." in nom.split("/") or ":" in nom or "\\" in nom:
                raise SystemExit(f"Contenu inattendu dans l'archive : {nom}")
            vers = os.path.join(provisoire, *nom[len(tete):].split("/"))
            os.makedirs(os.path.dirname(vers), exist_ok=True)
            with open(vers, "wb") as f:
                shutil.copyfileobj(archive.extractfile(membre), f)
    for c in correctifs:
        corrige(provisoire, c)
        print("corrigé :", os.path.basename(c))
    with open(os.path.join(provisoire, ".prepare"), "w", encoding="utf-8") as f:
        f.write(empreinte)
    shutil.rmtree(ici, ignore_errors=True)
    os.rename(provisoire, ici)
    print(f"acadrust {ACADRUST} : prêt")


def module_loricad():
    contenu = telecharge(
        f"https://raw.githubusercontent.com/OpenEngineeringSoftware/LoriCAD/{LORICAD}/sdk/python/loricad/__init__.py",
        LORICAD_SHA256,
    )
    ici = os.path.join(RACINE, "sdk", "loricad")
    os.makedirs(ici, exist_ok=True)
    # Fins de ligne de Windows, comme dans le paquet 1.0.0 essayé dans LoriCAD.
    with open(os.path.join(ici, "__init__.py"), "wb") as f:
        f.write(contenu.replace(b"\n", b"\r\n"))
    print(f"module loricad : prêt (commit {LORICAD[:8]})")


if __name__ == "__main__":
    acadrust()
    module_loricad()
