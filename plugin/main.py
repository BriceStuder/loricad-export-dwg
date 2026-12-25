"""Export DWG : la commande EXPORTDWG enregistre une copie du dessin en DWG 2018.

Ce fichier ne fait que relier le parcours (``parcours.py``) à LoriCAD.
"""

import os
import sys

try:
    import loricad
except ImportError:
    # Un LoriCAD compilé soi-même n'a pas toujours son dossier sdk/ à côté de
    # lui : la copie de secours du module, telle que LoriCAD la fournit.
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "secours"))
    import loricad

import parcours
import textes
import windows

# LoriCAD lance l'extension dans le dossier où elle est installée, que Windows
# refuse alors de remplacer : en sortir permet d'installer une version plus
# récente sans rien arrêter.
os.chdir(loricad.data_dir() or os.path.expanduser("~"))


def export(cmd):
    return parcours.Export(cmd, loricad, loricad.data_dir(), loricad.plugin_dir())


@loricad.command(parcours.COMMANDE, textes.Textes(windows.langue())("commande"))
def export_dwg(cmd):
    export(cmd).lance()


@loricad.on("panel.clicked")
def bouton(event):
    """« Copier le chemin » de la fenêtre d'autorisation."""
    donnees = loricad.data_dir()
    if event.data.get("panel") != parcours.PANNEAU or not donnees:
        return
    ici = export(None)
    dossier = parcours.Atelier(donnees).dossier
    mot = "copie" if windows.copie_texte(dossier) else "copie_impossible"
    ici.montre_autorisation(dossier, ici.t(mot))


if loricad.data_dir():
    parcours.Atelier(loricad.data_dir()).balaie()

loricad.run()
