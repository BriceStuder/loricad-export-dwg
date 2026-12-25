"""Ce que les deux jeux de tests partagent : le convertisseur, et un DXF minuscule."""

import json
import os
import subprocess
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(RACINE, "plugin")
EXE = os.path.join(RACINE, "convertisseur", "target", "release", "convertisseur-dwg.exe")
sys.path.insert(0, PLUGIN)
sys.dont_write_bytecode = True


def dxf(entites="", version="AC1015", blocs="", objets=""):
    def section(nom, corps):
        return f"0\nSECTION\n2\n{nom}\n{corps}0\nENDSEC\n"

    return (
        section("HEADER", f"9\n$ACADVER\n1\n{version}\n")
        + (section("BLOCKS", blocs) if blocs else "")
        + section("ENTITIES", entites)
        + (section("OBJECTS", objets) if objets else "")
        + "0\nEOF\n"
    )


LIGNE = "0\nLINE\n5\n{h}\n100\nAcDbEntity\n8\n0\n100\nAcDbLine\n10\n0\n20\n0\n30\n0\n11\n{x}\n21\n5\n31\n0\n"


def lignes(n):
    return "".join(LIGNE.format(h=f"{0x100 + i:X}", x=i + 1) for i in range(n))


def texte(valeur, version_de_justification=0):
    return (
        "0\nTEXT\n5\n90\n100\nAcDbEntity\n8\n0\n100\nAcDbText\n10\n5\n20\n5\n30\n0\n40\n2\n1\n"
        + valeur
        + (f"\n72\n{version_de_justification}\n11\n5\n21\n5\n31\n0\n" if version_de_justification else "\n")
        + "100\nAcDbText\n"
    )


def ecris(chemin, contenu):
    with open(chemin, "w", encoding="utf-8", newline="\r\n") as fichier:
        fichier.write(contenu)
    return chemin


def convertis(entree, sortie, travail):
    """Le code de retour et le compte rendu du convertisseur."""
    fini = subprocess.run(
        [EXE, "--dxf", entree, "--dwg", sortie, "--travail", travail],
        capture_output=True, timeout=60, check=False,
    )
    return fini.returncode, json.loads(fini.stdout.decode("ascii"))
