"""Ce que l'utilisateur lit, en français et en anglais.

L'API de LoriCAD ne dit pas la langue de l'interface : c'est celle de Windows,
que LoriCAD suit aussi tant qu'on n'en choisit pas une autre. ``"langue": "fr"``
ou ``"en"`` dans ``reglages.json`` impose l'une des deux.
"""

import re

FR = {
    "commande": "Export DWG",
    "titre_boite": "Exporter en DWG 2018",
    "filtre": "Dessin AutoCAD 2018 (*.dwg)",
    "nom_defaut": "Dessin",
    "annuler": "Annuler",
    "fermer": "Fermer",
    "reessayer": "Réessayer",
    "autre_nom": "Autre nom...",
    "remplacer": "Remplacer",
    "enregistrer": "Enregistrer",
    "chemin": "Fichier",
    "existe": "Ce fichier existe déjà. Le remplacer ?",
    "conversion": "Conversion en DWG...",
    "abandon": "Export DWG annulé : aucun fichier n'a été modifié.",
    "reussi": "DWG enregistré et vérifié : {chemin} (format AutoCAD 2018).",
    "attention": "Attention : {texte}",
    "titre_attention": "DWG enregistré, avec des différences",
    "titre_erreur": "Le DWG n'a pas été enregistré",
    "intact": "Le dessin ouvert n'a pas changé, et un DWG déjà présent est resté comme il était.",
    "voir_liste": "... et {n} autres",
    # Première utilisation
    "autoriser_titre": "Une autorisation à donner",
    "autoriser_commande": "Export DWG : il faut d'abord autoriser un dossier (une seule fois). Suivez la fenêtre « Une autorisation à donner », puis relancez EXPORTDWG.",
    "autoriser": [
        "Avant d'écrire un fichier, une extension a besoin de votre accord. C'est à faire une seule fois.",
        "1. Cliquez sur « Copier le chemin ».",
        "2. Tapez OP, puis ouvrez l'onglet Automatisation.",
        "3. Sous « Dossiers autorisés », cliquez sur « Ajouter un dossier... », collez le chemin (Ctrl+V) dans la case « Dossier », puis validez.",
        "4. Cliquez sur OK, puis relancez EXPORTDWG.",
        "Ce dossier ne sert qu'aux fichiers provisoires de l'export. Laissez les autres cases de la page comme elles sont.",
    ],
    "copier": "Copier le chemin",
    "copie": "Le chemin est copié.",
    "copie_impossible": "Copie impossible : sélectionnez le chemin à la main.",
    "dossier": "Dossier",
    # Ce qui n'a pas été gardé
    "pertes": "non gardé : {n} {type} sur {total}.",
    "textes_changes": ("le contenu d'{n} texte, attribut ou cote a changé.", "le contenu de {n} textes, attributs ou cotes a changé."),
    "textes_decales": ("{n} texte justifié (centré, à droite...) sera décalé dans AutoCAD : cette version de LoriCAD l'exporte mal placé. Une version plus récente le corrigera.", "{n} textes justifiés (centrés, à droite...) seront décalés dans AutoCAD : cette version de LoriCAD les exporte mal placés. Une version plus récente le corrigera."),
    "introuvables": ("un fichier lié est introuvable, il manquera dans AutoCAD : {liste}", "{n} fichiers liés sont introuvables, ils manqueront dans AutoCAD : {liste}"),
    "liens": "les images et les références externes restent des fichiers à part : envoyez-les avec le DWG.",
    "hachures": "les hachures ne suivent plus leur contour si on le modifie (non associatives).",
    "tableaux": "les tableaux perdent leurs fonds, leurs bordures et leurs formats de nombres.",
    "cotes_raccourcies": "les cotes linéaires avec symbole de raccourcissement sont devenues de simples traits et textes.",
    "reperes": "les flèches des lignes de repère multiples deviennent des flèches pleines.",
    "blocs_dynamiques": "les blocs dynamiques sont devenus des blocs simples, dans leur forme actuelle.",
    "nettoyage": "le nettoyage des images (IMAGECLEAN) n'est pas repris : l'image d'origine s'affiche.",
    "champs": "les champs des attributs sont devenus du texte simple : ils gardent la valeur affichée, sans se mettre à jour.",
    "autre_note": "remarque de LoriCAD : {note}",
    # Erreurs
    "erreurs": {
        "bloc_ouvert": "L'éditeur de bloc est ouvert. Fermez-le, puis relancez l'export.",
        "dessin_ferme": "Le dessin a été fermé avant la fin de l'export.",
        "champ_attribut": "L'attribut « {detail} » contient un champ, que cette version de LoriCAD ne sait pas exporter. Mettez LoriCAD à jour, ou remplacez le champ par du texte dans cet attribut, puis relancez l'export.",
        "export_dxf": "LoriCAD n'a pas pu préparer le dessin : {detail}",
        "pas_de_dossier": "LoriCAD n'a pas donné de dossier de travail à l'extension. Coupez puis remettez l'extension dans les Options, onglet Plugins.",
        "travail_refuse": "Le dossier de travail de l'extension n'accepte pas l'écriture : {detail}",
        "travail_reseau": "Le dossier de travail de l'extension est sur le réseau, ce que LoriCAD n'autorise pas : {detail}",
        "cible_ouverte": "Ce fichier est ouvert dans un autre programme, sans doute AutoCAD. Fermez-le et réessayez, ou choisissez un autre nom.",
        "cible_lecture_seule": "Ce fichier est protégé (lecture seule). Choisissez un autre nom.",
        "cible_dossier": "Un dossier porte déjà ce nom. Choisissez un autre nom.",
        "dossier_refuse": "Windows n'autorise pas l'écriture dans ce dossier. Choisissez-en un autre.",
        "dossier_absent": "Ce dossier n'existe pas ou n'est plus accessible. Choisissez-en un autre.",
        "disque_plein": "Il n'y a plus assez de place sur ce disque.",
        "ecriture": "Le fichier n'a pas pu être écrit : {detail}",
        "dxf_illisible": "La conversion n'a pas pu lire le dessin préparé par LoriCAD ({detail}).",
        "conversion": "La conversion en DWG a échoué ({detail}).",
        "verification": "Le DWG fabriqué n'a pas passé la vérification, il n'a donc pas été enregistré ({detail}).",
        "interne": "La conversion s'est arrêtée sur une erreur ({detail}). Gardez ce dessin : il aidera à corriger le problème.",
        "pas_de_convertisseur": "Le programme de conversion manque dans l'extension. Un antivirus l'a peut-être écarté : réinstallez l'extension.",
        "convertisseur_bloque": "Windows a refusé de lancer le programme de conversion : {detail}",
        "systeme": "Cette version de l'extension ne marche que sous Windows.",
    },
    "types": {
        "LINE": "lignes", "LWPOLYLINE": "polylignes", "POLYLINE": "polylignes", "CIRCLE": "cercles",
        "ARC": "arcs", "ELLIPSE": "ellipses", "SPLINE": "splines", "TEXT": "textes", "MTEXT": "textes multilignes",
        "INSERT": "blocs insérés", "DIMENSION": "cotes", "HATCH": "hachures", "LEADER": "lignes de repère",
        "MULTILEADER": "lignes de repère multiples", "ACAD_TABLE": "tableaux", "IMAGE": "images",
        "VIEWPORT": "fenêtres de présentation", "POINT": "points", "ATTDEF": "définitions d'attributs",
    },
}

EN = {
    "commande": "Export DWG",
    "titre_boite": "Export as DWG 2018",
    "filtre": "AutoCAD 2018 drawing (*.dwg)",
    "nom_defaut": "Drawing",
    "annuler": "Cancel",
    "fermer": "Close",
    "reessayer": "Try again",
    "autre_nom": "Another name...",
    "remplacer": "Replace",
    "enregistrer": "Save",
    "chemin": "File",
    "existe": "This file already exists. Replace it?",
    "conversion": "Converting to DWG...",
    "abandon": "DWG export cancelled: no file was changed.",
    "reussi": "DWG saved and checked: {chemin} (AutoCAD 2018 format).",
    "attention": "Note: {texte}",
    "titre_attention": "DWG saved, with differences",
    "titre_erreur": "The DWG was not saved",
    "intact": "The open drawing has not changed, and a DWG that was already there is as it was.",
    "voir_liste": "... and {n} more",
    "autoriser_titre": "One permission to give",
    "autoriser_commande": "Export DWG: a folder has to be approved first (only once). Follow the \"One permission to give\" window, then run EXPORTDWG again.",
    "autoriser": [
        "A plugin needs your approval before it writes a file. You do this only once.",
        "1. Click \"Copy the path\".",
        "2. Type OP, then open the Automation tab.",
        "3. Under \"Approved folders\", click \"Add folder...\", paste the path (Ctrl+V) in the \"Folder\" box and confirm.",
        "4. Click OK, then run EXPORTDWG again.",
        "This folder only holds the export's temporary files. Leave the other boxes on that page as they are.",
    ],
    "copier": "Copy the path",
    "copie": "The path is copied.",
    "copie_impossible": "Could not copy: select the path by hand.",
    "dossier": "Folder",
    "pertes": "not kept: {n} {type} out of {total}.",
    "textes_changes": ("the contents of {n} text, attribute or dimension changed.", "the contents of {n} texts, attributes or dimensions changed."),
    "textes_decales": ("{n} justified text (centred, right...) will be shifted in AutoCAD: this version of LoriCAD exports it in the wrong place. A newer version will fix this.", "{n} justified texts (centred, right...) will be shifted in AutoCAD: this version of LoriCAD exports them in the wrong place. A newer version will fix this."),
    "introuvables": ("a linked file cannot be found and will be missing in AutoCAD: {liste}", "{n} linked files cannot be found and will be missing in AutoCAD: {liste}"),
    "liens": "images and external references stay separate files: send them with the DWG.",
    "hachures": "hatches no longer follow their boundary when it changes (not associative).",
    "tableaux": "tables lose their fills, borders and number formats.",
    "cotes_raccourcies": "linear dimensions with a jog line became plain lines and text.",
    "reperes": "multileader arrowheads become closed filled ones.",
    "blocs_dynamiques": "dynamic blocks became ordinary blocks, in the shape they have now.",
    "nettoyage": "image clean-up (IMAGECLEAN) is not carried over: the original picture shows.",
    "champs": "data fields in attributes became plain text: they keep the value shown and no longer update.",
    "autre_note": "LoriCAD says: {note}",
    "erreurs": {
        "bloc_ouvert": "The Block Editor is open. Close it, then export again.",
        "dessin_ferme": "The drawing was closed before the export finished.",
        "champ_attribut": "The attribute \"{detail}\" holds a data field, which this version of LoriCAD cannot export. Update LoriCAD, or replace the field with text in that attribute, then export again.",
        "export_dxf": "LoriCAD could not prepare the drawing: {detail}",
        "pas_de_dossier": "LoriCAD gave the plugin no working folder. Switch the plugin off and on again in Settings, Plugins tab.",
        "travail_refuse": "The plugin's working folder cannot be written to: {detail}",
        "travail_reseau": "The plugin's working folder is on the network, which LoriCAD does not allow: {detail}",
        "cible_ouverte": "This file is open in another program, probably AutoCAD. Close it and try again, or choose another name.",
        "cible_lecture_seule": "This file is protected (read-only). Choose another name.",
        "cible_dossier": "A folder already has this name. Choose another name.",
        "dossier_refuse": "Windows does not allow writing in this folder. Choose another one.",
        "dossier_absent": "This folder does not exist or cannot be reached. Choose another one.",
        "disque_plein": "There is not enough room left on this disk.",
        "ecriture": "The file could not be written: {detail}",
        "dxf_illisible": "The converter could not read the drawing LoriCAD prepared ({detail}).",
        "conversion": "The conversion to DWG failed ({detail}).",
        "verification": "The DWG did not pass its check, so it was not saved ({detail}).",
        "interne": "The conversion stopped on an error ({detail}). Keep this drawing: it will help to fix the problem.",
        "pas_de_convertisseur": "The converter is missing from the plugin. An antivirus may have removed it: install the plugin again.",
        "convertisseur_bloque": "Windows refused to start the converter: {detail}",
        "systeme": "This version of the plugin only works on Windows.",
    },
    "types": {
        "LINE": "lines", "LWPOLYLINE": "polylines", "POLYLINE": "polylines", "CIRCLE": "circles", "ARC": "arcs",
        "ELLIPSE": "ellipses", "SPLINE": "splines", "TEXT": "texts", "MTEXT": "multiline texts",
        "INSERT": "block references", "DIMENSION": "dimensions", "HATCH": "hatches", "LEADER": "leaders",
        "MULTILEADER": "multileaders", "ACAD_TABLE": "tables", "IMAGE": "images", "VIEWPORT": "layout viewports",
        "POINT": "points", "ATTDEF": "attribute definitions",
    },
}

LANGUES = {"fr": FR, "en": EN}

# Ce que LoriCAD dit d'un export DXF, reconnu à un bout de phrase. ``None`` :
# un détail du format, sans effet visible, que l'on ne répète pas.
NOTES = [
    ("Rectangles were written as closed polylines", None),
    ("Text styles that use the bundled font", None),
    ("Blocks were written as BLOCK records", None),
    ("Multiline attributes need the DXF 2007 format", None),
    ("Dimensions were written as DIMENSION entities", None),
    ("Images were written by the path", "liens"),
    ("written by name and saved path", "liens"),
    ("Hatches were written without the objects they follow", "hachures"),
    ("written as ACAD_TABLE entities", "tableaux"),
    ("jog line dimension", "cotes_raccourcies"),
    ("Multileaders were written", "reperes"),
    ("written as ordinary blocks", "blocs_dynamiques"),
    ("(IMAGECLEAN) were not written", "nettoyage"),
    ("held data fields, which the DXF file does not keep", "champs"),
]


class Textes:
    """Les textes d'une langue : ``t("reussi", chemin=...)``."""

    def __init__(self, langue):
        self.langue = langue if langue in LANGUES else "en"
        self._mots = LANGUES[self.langue]

    def __call__(self, cle, **valeurs):
        return self._mots[cle].format(**valeurs)

    def liste(self, cle):
        return list(self._mots[cle])

    def nombre(self, cle, n, **valeurs):
        """La phrase du singulier ou du pluriel."""
        return self._mots[cle][0 if n <= 1 else 1].format(n=self.entier(n), **valeurs)

    def entier(self, n):
        return f"{n:,}".replace(",", "\u00a0" if self.langue == "fr" else ",")

    def erreur(self, code, detail=""):
        erreurs = self._mots["erreurs"]
        return erreurs.get(code, erreurs["interne"]).format(detail=detail or code)

    def type(self, nom):
        return self._mots["types"].get(nom, nom)

    def notes(self, notes):
        """Les remarques de LoriCAD utiles à l'utilisateur, chacune une fois."""
        vues = []
        for note in notes:
            for morceau, cle in NOTES:
                if morceau in note:
                    phrase = self(cle) if cle else None
                    break
            else:
                phrase = self("autre_note", note=note)
            if phrase and phrase not in vues:
                vues.append(phrase)
        return vues


def attribut_en_cause(message):
    """Le nom de l'attribut que LoriCAD refuse d'exporter, s'il s'agit de cela.

    Seuls les LoriCAD d'avant le 27 décembre 2026 (LoriCAD#763) refusent."""
    trouve = re.search(r'attribute "(.*)" holds a data field', message)
    return trouve.group(1) if trouve else None
