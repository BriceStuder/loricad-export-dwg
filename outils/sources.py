"""Prépare ce que le dépôt ne contient pas, à refaire une fois par clone :

    python outils/sources.py

Le module Python de LoriCAD, pris à un commit précis, va dans
``sdk/loricad/__init__.py`` : le paquet en contient une copie de secours. Le
téléchargement est comparé à la somme SHA-256 écrite ici ; un fichier différent
arrête tout."""

import hashlib
import os
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
    module_loricad()
