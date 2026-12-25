"""Le parcours d'un export : LoriCAD écrit un DXF provisoire, l'utilisateur
choisit le nom du DWG, le convertisseur le fabrique, le vérifie et le met en
place. Rien ici n'importe ``loricad`` : la commande et l'API sont passées, pour
que les tests jouent les deux."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid

import textes
import windows

COMMANDE = "EXPORTDWG"
PANNEAU = "autorisation"
# Ce qui revient au choix du nom, et ce qui se règle en fermant le fichier.
AUTRE_NOM = {
    "cible_ouverte", "cible_lecture_seule", "cible_dossier", "dossier_refuse",
    "dossier_absent", "disque_plein", "ecriture",
}
AUTRE = "autre nom"
DESSINS_RETENUS = 50
_RESERVES = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)}


class Refus(Exception):
    """L'export ne peut pas se faire : un code de ``textes`` et un détail."""

    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class AutorisationManquante(Exception):
    """Le dossier de travail n'est pas dans les dossiers autorisés."""


def nom_propre(titre, defaut):
    """Un nom de fichier sans extension tiré du titre du dessin."""
    nom = re.sub(r"\.(lcad|odraft|dxf|dwg)$", "", titre.strip(), flags=re.IGNORECASE)
    nom = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", nom)[:100].rstrip(". ").lstrip()
    if not nom or nom.split(".")[0].upper() in _RESERVES:
        return defaut
    return nom


def programme(dossier_du_plugin):
    """Le convertisseur livré pour ce système, ou un refus clair."""
    if sys.platform == "win32":
        chemin = os.path.join(dossier_du_plugin, "bin", "windows-x64", "convertisseur-dwg.exe")
    elif sys.platform.startswith("linux"):
        chemin = os.path.join(dossier_du_plugin, "bin", "linux-x64", "convertisseur-dwg")
        if not os.path.isfile(chemin):
            raise Refus("systeme")
    else:
        raise Refus("systeme")
    if not os.path.isfile(chemin):
        raise Refus("pas_de_convertisseur")
    return chemin


class Reglages:
    """Le dernier dossier et le DWG de chaque dessin, d'une fois à l'autre. Un
    fichier absent ou abîmé donne les valeurs de départ."""

    def __init__(self, dossier_des_donnees):
        self._chemin = os.path.join(dossier_des_donnees, "reglages.json")
        try:
            with open(self._chemin, encoding="utf-8") as fichier:
                lu = json.load(fichier)
        except (OSError, ValueError):
            lu = {}
        self._valeurs = lu if isinstance(lu, dict) else {}

    @property
    def langue(self):
        return self._valeurs.get("langue")

    def propose(self, titre, nom):
        """Le dossier et le nom à proposer pour le dessin ``titre``."""
        dessins = self._valeurs.get("dessins")
        dernier = dessins.get(titre) if isinstance(dessins, dict) else None
        if isinstance(dernier, str) and os.path.isdir(os.path.dirname(dernier)):
            return os.path.split(dernier)
        dossier = self._valeurs.get("dossier")
        if not isinstance(dossier, str) or not os.path.isdir(dossier):
            dossier = os.path.join(os.path.expanduser("~"), "Documents")
        return (dossier if os.path.isdir(dossier) else ""), nom + ".dwg"

    def retient(self, titre, dwg):
        dessins = self._valeurs.get("dessins")
        dessins = dict(dessins) if isinstance(dessins, dict) else {}
        dessins.pop(titre, None)
        dessins[titre] = dwg
        self._valeurs["dessins"] = dict(list(dessins.items())[-DESSINS_RETENUS:])
        self._valeurs["dossier"] = os.path.dirname(dwg)
        provisoire = self._chemin + ".tmp"
        try:
            with open(provisoire, "w", encoding="utf-8") as fichier:
                json.dump(self._valeurs, fichier, ensure_ascii=False, indent=1)
            os.replace(provisoire, self._chemin)
        except OSError:
            pass  # l'export a réussi : ne pas l'annoncer comme un échec


class Atelier:
    """Le dossier autorisé, où chaque export a un sous-dossier à lui, effacé à
    la fin. Ce qu'un arrêt brutal a laissé est effacé au démarrage suivant."""

    def __init__(self, dossier_des_donnees):
        self.dossier = os.path.join(dossier_des_donnees, "travail")

    def prepare(self):
        try:
            os.makedirs(self.dossier, exist_ok=True)
        except OSError as erreur:
            raise Refus("travail_refuse", erreur.strerror or str(erreur)) from erreur

    def balaie(self):
        """Efface les exports interrompus, jamais celui d'un autre LoriCAD ouvert."""
        try:
            anciens = [e.path for e in os.scandir(self.dossier) if e.is_dir(follow_symlinks=False)]
        except OSError:
            return
        for ancien in anciens:
            if not re.fullmatch(r"[0-9a-f]{12}", os.path.basename(ancien)):
                continue  # pas à nous
            verrou = os.path.join(ancien, "verrou")
            try:
                # Sous Windows un verrou tenu ne s'efface pas ; ailleurs, l'âge en décide.
                if sys.platform != "win32" and time.time() - os.path.getmtime(ancien) < 86400:
                    continue
                if os.path.exists(verrou):
                    os.remove(verrou)
            except OSError:
                continue
            enleve_provisoire(ancien)
            shutil.rmtree(ancien, ignore_errors=True)

    def ouvre(self):
        return Etabli(self)


def enleve_provisoire(etabli):
    """Efface le fichier que le convertisseur, arrêté net, a pu laisser à côté
    du DWG : il en note le chemin avant de l'écrire."""
    note = os.path.join(etabli, "a-enlever.txt")
    try:
        with open(note, encoding="utf-8") as fichier:
            chemin = fichier.read().strip()
        if re.fullmatch(r"~export-dwg-\d+\.tmp", os.path.basename(chemin)):
            os.remove(chemin)
    except (OSError, ValueError):
        pass


class Etabli:
    """Le sous-dossier d'un export (``with``)."""

    def __init__(self, atelier):
        self.dossier = os.path.join(atelier.dossier, uuid.uuid4().hex[:12])
        self._verrou = None

    def __enter__(self):
        try:
            os.mkdir(self.dossier)
            self._verrou = open(os.path.join(self.dossier, "verrou"), "wb")
        except OSError as erreur:
            shutil.rmtree(self.dossier, ignore_errors=True)
            raise Refus("travail_refuse", erreur.strerror or str(erreur)) from erreur
        return self

    def __exit__(self, *_):
        self._verrou.close()
        enleve_provisoire(self.dossier)
        # Un antivirus peut tenir le DXF un instant.
        for _essai in range(10):
            shutil.rmtree(self.dossier, ignore_errors=True)
            if not os.path.exists(self.dossier):
                return
            time.sleep(0.1)


class Export:
    """Un appel de la commande. ``cmd`` est la commande de LoriCAD, ``appelle``
    l'API (``loricad.call``), ``erreur_api`` l'exception de ses refus."""

    ATTENTE = 0.1  # entre deux regards sur un travail en cours

    def __init__(self, cmd, api, donnees, plugin):
        self.cmd = cmd
        self.api = api
        self.plugin = plugin
        self.donnees = donnees
        self.dessin = None
        self.reglages = Reglages(donnees) if donnees else None
        langue = (self.reglages and self.reglages.langue) or windows.langue()
        self.t = textes.Textes(langue)

    # ---- Le déroulement ----

    def lance(self):
        try:
            self._deroule()
        except Refus as refus:
            self._explique(refus)

    def _deroule(self):
        if not self.donnees:
            raise Refus("pas_de_dossier")
        convertisseur = programme(self.plugin)
        titre = self._titre()
        atelier = Atelier(self.donnees)
        atelier.prepare()
        with atelier.ouvre() as etabli:
            # Le DXF d'abord : une autorisation manquante se dit avant de
            # demander un nom, et le nom peut changer sans tout refaire.
            nom = nom_propre(titre, self.t("nom_defaut"))
            dxf = os.path.join(etabli.dossier, nom + ".dxf")
            try:
                notes = self._exporte_dxf(dxf)
            except AutorisationManquante:
                self._demande_autorisation(atelier.dossier)
                return
            self._enleve_panneau()
            dossier, propose = self.reglages.propose(titre, nom)
            while True:
                dwg = self._choisit(dossier, propose)
                bilan = None
                if dwg is not None:
                    dossier, propose = os.path.split(dwg)
                    bilan = self._convertit_ou_demande(convertisseur, dxf, dwg, etabli.dossier)
                if bilan == AUTRE:
                    continue
                if bilan is None:
                    # Un retour normal : lever ``Cancelled`` ici laisserait la
                    # commande ouverte, car LoriCAD ne l'a pas terminée lui-même.
                    self.cmd.say(self.t("abandon"))
                    return
                break
        self.reglages.retient(titre, dwg)
        self._rend_compte(dwg, bilan, notes)

    def _titre(self):
        """Le titre du dessin où la commande a été lancée."""
        for dessin in self.api.call("documents.list")["documents"]:
            # Avant le 22-12-2026, LoriCAD ne disait pas à la commande dans quel
            # dessin elle est : c'est celui que l'utilisateur a sous les yeux.
            ici = self.cmd.document_id
            if dessin["document_id"] == ici if ici else dessin["active"]:
                if not dessin.get("available", True):
                    raise Refus("bloc_ouvert")
                self.dessin = dessin["document_id"]
                return dessin["title"]
        raise Refus("dessin_ferme")

    def _toujours_la(self):
        """Lève ``Cancelled`` si l'utilisateur a fait Échap. Pour le savoir, il
        faut poser une question à la commande : les données d'un objet
        quelconque, que toutes les versions de LoriCAD connaissent. Qu'il
        existe ou non n'importe pas."""
        try:
            self.cmd.get_data("0")
        except self.api.Cancelled:
            raise
        except self.api.LoriCADError as erreur:
            if erreur.code == "instance_gone":
                raise

    # ---- Le DXF ----

    def _exporte_dxf(self, dxf):
        """Fait écrire le DXF par LoriCAD ; ses remarques."""
        try:
            etat = self.api.call(
                "files.export", document_id=self.dessin, path=dxf, format="dxf"
            )
            while etat["state"] in ("running", "awaiting_consent"):
                time.sleep(self.ATTENTE)
                try:
                    self._toujours_la()
                except self.api.Cancelled:
                    self.api.call("operations.cancel", operation_id=etat["operation_id"])
                    raise
                etat = self.api.call("operations.get", operation_id=etat["operation_id"])
        except self.api.Cancelled:
            raise
        except self.api.LoriCADError as erreur:
            raise self._refus_de_l_api(erreur.code, erreur.message, dxf) from erreur
        if etat["state"] == "cancelled":
            raise Refus("export_dxf", etat["state"])
        if etat["state"] != "succeeded":
            erreur = etat.get("error") or {}
            raise self._refus_de_l_api(erreur.get("code", ""), erreur.get("message", ""), dxf)
        return etat.get("notes") or []

    def _refus_de_l_api(self, code, message, dxf):
        if code == "path_denied":
            if dxf.startswith("\\\\"):
                return Refus("travail_reseau", os.path.dirname(dxf))
            if "approved" in message:
                return AutorisationManquante()
        attribut = textes.attribut_en_cause(message)
        if attribut:
            return Refus("champ_attribut", attribut)
        codes = {"block_editor_open": "bloc_ouvert", "document_closed": "dessin_ferme"}
        return Refus(codes.get(code, "export_dxf"), message or code)

    def _demande_autorisation(self, dossier):
        """Une fenêtre qui reste ouverte pendant que l'utilisateur va autoriser
        le dossier dans les Options. Le plugin ne touche pas à ce réglage."""
        self.cmd.say(self.t("autoriser_commande"))
        self.montre_autorisation(dossier)
        self.api.show_panel(PANNEAU)

    def montre_autorisation(self, dossier, mot=""):
        api, t = self.api, self.t
        lignes = [api.text(ligne) for ligne in t.liste("autoriser")]
        elements = [
            lignes[0], api.separator(), lignes[1],
            api.button("copier", t("copier")),
            api.value(t("dossier"), dossier),
        ]
        if mot:
            elements.append(api.text(mot))
        elements += [api.separator(), *lignes[2:5], api.separator(), lignes[5]]
        api.set_panel(PANNEAU, t("autoriser_titre"), elements, window=True)

    def _enleve_panneau(self):
        try:
            self.api.remove_panel(PANNEAU)
        except self.api.LoriCADError:
            pass  # il n'était pas ouvert

    # ---- Le nom du DWG ----

    def _choisit(self, dossier, nom):
        """Le chemin du DWG, l'accord pour remplacer compris, ou ``None``."""
        while True:
            try:
                fenetre = windows.fenetre_de(os.getppid())
                choix = windows.demande_fichier(
                    self.t("titre_boite"), self.t("filtre"), dossier, nom, fenetre
                )
                demande = True
            except OSError:
                choix = self._demande_dans_loricad(os.path.join(dossier, nom))
                demande = False
            self._toujours_la()
            if not choix:
                return None
            dwg = os.path.abspath(choix)
            if not dwg.lower().endswith(".dwg"):
                dwg += ".dwg"
                demande = False
            if demande or not os.path.exists(dwg) or self._accepte_de_remplacer(dwg):
                return dwg
            dossier, nom = os.path.split(dwg)

    def _demande_dans_loricad(self, propose):
        """Sans la boîte du système : un formulaire de LoriCAD."""
        bouton, valeurs = self.cmd.form(
            self.t("titre_boite"),
            [self.api.text_input("chemin", self.t("chemin"), propose)],
            buttons=[self.t("annuler"), self.t("enregistrer")],
        )
        chemin = valeurs.get("chemin", "").strip().strip('"')
        return os.path.expanduser(chemin) if bouton == self.t("enregistrer") and chemin else None

    def _accepte_de_remplacer(self, dwg):
        bouton, _ = self.cmd.form(
            self.t("titre_boite"),
            [self.api.text(dwg), self.api.text(self.t("existe"))],
            buttons=[self.t("remplacer"), self.t("annuler")],
        )
        return bouton == self.t("remplacer")

    # ---- La conversion ----

    def _convertit_ou_demande(self, convertisseur, dxf, dwg, travail):
        """Le bilan, ``AUTRE`` pour choisir un autre nom ou ``None`` pour
        abandonner. Un fichier ouvert ailleurs peut être fermé et l'export
        repris là où il en était."""
        while True:
            bilan = self._convertit(convertisseur, dxf, dwg, travail)
            if bilan["etat"] == "ok":
                return bilan
            code, detail = bilan["code"], bilan.get("detail", "")
            if code not in AUTRE_NOM:
                raise Refus(code, detail)
            bouton, _ = self.cmd.form(
                self.t("titre_erreur"),
                [
                    self.api.text(dwg),
                    self.api.text(self.t.erreur(code, detail)),
                    self.api.text(self.t("intact")),
                ],
                buttons=[self.t("annuler"), self.t("autre_nom"), self.t("reessayer")],
            )
            if bouton == self.t("autre_nom"):
                return AUTRE
            if bouton != self.t("reessayer"):
                return None

    def _convertit(self, convertisseur, dxf, dwg, travail):
        try:
            tache = subprocess.Popen(
                [convertisseur, "--dxf", dxf, "--dwg", dwg, "--travail", travail],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=travail,
                **windows.options_sans_console(),
            )
        except OSError as erreur:
            raise Refus("convertisseur_bloque", erreur.strerror or str(erreur)) from erreur
        try:
            debut, dit = time.monotonic(), False
            while True:
                try:
                    sortie, _ = tache.communicate(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    if not dit and time.monotonic() - debut > 1:
                        self.cmd.say(self.t("conversion"))
                        dit = True
                    self._toujours_la()
        finally:
            # Échap, ou une erreur : le convertisseur ne finit pas dans le dos
            # de l'utilisateur, et ne laisse rien à côté du DWG.
            if tache.poll() is None:
                tache.kill()
                tache.communicate()
                enleve_provisoire(travail)
        try:
            bilan = json.loads(sortie.decode("ascii"))
            if bilan["etat"] == "ok" and tache.returncode == 0:
                return bilan
            return {"etat": "erreur", "code": bilan["code"], "detail": bilan.get("detail", "")}
        except (ValueError, KeyError, TypeError):
            enleve_provisoire(travail)
            code = tache.returncode & 0xFFFFFFFF
            return {"etat": "erreur", "code": "interne", "detail": f"code 0x{code:X}"}

    # ---- Le compte rendu ----

    def _rend_compte(self, dwg, bilan, notes):
        t = self.t
        self.cmd.say(t("reussi", chemin=dwg))
        graves = [
            t("pertes", n=t.entier(p["dxf"] - p["dwg"]), total=t.entier(p["dxf"]), type=t.type(p["type"]))
            for p in bilan["pertes"]
        ]
        for cle in ("textes_changes", "textes_decales"):
            if bilan[cle]:
                graves.append(t.nombre(cle, bilan[cle]))
        absents = bilan["introuvables"]
        if absents:
            liste = ", ".join(absents[:5])
            if len(absents) > 5:
                liste += " " + t("voir_liste", n=len(absents) - 5)
            graves.append(t.nombre("introuvables", len(absents), liste=liste))
        remarques = t.notes(notes)
        for phrase in graves + remarques:
            self.cmd.say(t("attention", texte=phrase))
        # Ce qui manque vraiment mérite plus qu'une ligne de commande.
        if graves:
            lignes = [self.api.text(p[0].upper() + p[1:]) for p in graves + remarques]
            self.cmd.form(t("titre_attention"), [self.api.text(dwg), *lignes], buttons=[t("fermer")])

    def _explique(self, refus):
        phrase = self.t.erreur(refus.code, refus.detail)
        self.cmd.say(f"{self.t('titre_erreur')} : {phrase}" if self.t.langue == "fr" else f"{self.t('titre_erreur')}: {phrase}")
        self.cmd.form(
            self.t("titre_erreur"),
            [self.api.text(phrase), self.api.text(self.t("intact"))],
            buttons=[self.t("fermer")],
        )
