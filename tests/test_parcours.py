"""Le parcours du plugin, avec un faux LoriCAD et le vrai convertisseur."""

import json
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

import outils
from outils import dxf, lignes, texte

import parcours
import textes
import windows


class LoriCADError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


class Cancelled(LoriCADError):
    pass


NON_AUTORISE = LoriCADError(
    "path_denied",
    "No folder has been approved yet. Ask the user to add one in LoriCAD (Settings > Automation).",
)


class FauxLoriCAD:
    """L'API vue du plugin : écrit ``contenu`` quand on lui demande un DXF."""

    LoriCADError, Cancelled = LoriCADError, Cancelled

    def __init__(self, contenu, titre="plan.lcad", notes=(), refus=None, echec=None, attente=1, libre=True):
        self.contenu, self.titre, self.notes = contenu, titre, list(notes)
        self.refus, self.echec, self.attente, self.libre = refus, echec, attente, libre
        self.appels, self.panneaux, self.dxf = [], {}, None

    def call(self, operation, **arguments):
        self.appels.append(operation)
        if operation == "documents.list":
            return {"documents": [
                {"document_id": "autre", "title": "autre.lcad", "available": True, "active": False},
                {"document_id": "doc", "title": self.titre, "available": self.libre, "active": True},
            ]}
        if operation == "files.export":
            assert arguments["document_id"] == "doc" and arguments["format"] == "dxf"
            if self.refus:
                raise self.refus
            self.dxf = arguments["path"]
            return {"operation_id": "op_1", "state": "running"}
        if operation == "operations.cancel":
            return {"operation_id": "op_1", "state": "cancelled"}
        assert operation == "operations.get"
        self.attente -= 1
        if self.attente > 0:
            return {"operation_id": "op_1", "state": "running"}
        if self.echec:
            return {"operation_id": "op_1", "state": "failed", "error": self.echec}
        outils.ecris(self.dxf, self.contenu)
        return {"operation_id": "op_1", "state": "succeeded", "notes": self.notes}

    def set_panel(self, nom, titre, elements, window=False):
        self.panneaux[nom] = elements

    def show_panel(self, nom):
        self.appels.append("montre")

    def remove_panel(self, nom):
        if self.panneaux.pop(nom, None) is None:
            raise LoriCADError("invalid_arguments", "No such panel.")

    def __getattr__(self, genre):  # text, button, value, separator, text_input
        if genre not in ("text", "button", "value", "separator", "text_input"):
            raise AttributeError(genre)
        return lambda *a: (genre, *a)


class FausseCommande:
    document_id = "doc"

    def __init__(self, reponses=(), echap_apres=None):
        self.dits, self.formulaires = [], []
        self.reponses, self.echap_apres = list(reponses), echap_apres

    def say(self, texte):
        self.dits.append(texte)

    def get_data(self, objet):
        if self.echap_apres is not None:
            self.echap_apres -= 1
            if self.echap_apres < 0:
                raise Cancelled("cancelled", "Esc")
        raise LoriCADError("invalid_reference", "No such object.")

    def form(self, titre, elements, buttons=None):
        self.formulaires.append((titre, elements, buttons))
        reponse = self.reponses.pop(0) if self.reponses else buttons[-1]
        if callable(reponse):
            reponse = reponse()
        return reponse if isinstance(reponse, tuple) else (reponse, {})


class Parcours(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="parcours été ")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.donnees = os.path.join(self.base, "données")
        self.plans = os.path.join(self.base, "Mes plans")
        self.plugin = os.path.join(self.base, "plugin")
        bin_ = os.path.join(self.plugin, "bin", "windows-x64")
        for dossier in (self.donnees, self.plans, bin_):
            os.makedirs(dossier)
        self.exe = shutil.copy(outils.EXE, bin_)
        self.dwg = os.path.join(self.plans, "Rez-de-chaussée d'été.dwg")
        self.choix = [self.dwg]
        self.proposes = []
        for nom, faux in (
            ("demande_fichier", self.boite), ("fenetre_de", lambda pid: None), ("langue", lambda: "fr"),
        ):
            p = mock.patch.object(windows, nom, faux)
            p.start()
            self.addCleanup(p.stop)

    def boite(self, titre, filtre, dossier, nom, proprietaire):
        self.proposes.append((dossier, nom))
        choix = self.choix.pop(0)
        if isinstance(choix, Exception):
            raise choix
        return choix

    def lance(self, api, cmd=None):
        cmd = cmd or FausseCommande()
        try:
            parcours.Export(cmd, api, self.donnees, self.plugin).lance()
            annule = False
        except Cancelled:
            annule = True
        # Quoi qu'il arrive, il ne reste rien de provisoire.
        travail = os.path.join(self.donnees, "travail")
        self.assertEqual(os.listdir(travail) if os.path.isdir(travail) else [], [])
        self.assertEqual([f for f in os.listdir(self.plans) if not f.lower().endswith(".dwg")], [])
        return cmd, annule

    def assert_dwg(self, chemin=None):
        with open(chemin or self.dwg, "rb") as fichier:
            self.assertEqual(fichier.read(6), b"AC1032")

    # ---- Quand tout va bien ----

    def test_le_dwg_est_enregistre_et_annonce(self):
        cmd, _ = self.lance(FauxLoriCAD(dxf(lignes(1200))))
        self.assert_dwg()
        self.assertEqual(cmd.dits, [f"DWG enregistré et vérifié : {self.dwg} (format AutoCAD 2018)."])
        self.assertEqual(cmd.formulaires, [])

    def test_avec_un_loricad_qui_ne_dit_pas_quel_dessin(self):
        cmd = FausseCommande()
        cmd.document_id = None
        self.lance(FauxLoriCAD(dxf(lignes(1))), cmd)
        self.assert_dwg()

    def test_en_anglais(self):
        with mock.patch.object(windows, "langue", lambda: "de"):
            cmd, _ = self.lance(FauxLoriCAD(dxf(lignes(1))))
        self.assertEqual(cmd.dits, [f"DWG saved and checked: {self.dwg} (AutoCAD 2018 format)."])

    def test_la_langue_des_reglages_l_emporte(self):
        outils.ecris(os.path.join(self.donnees, "reglages.json"), '{"langue": "en"}')
        cmd, _ = self.lance(FauxLoriCAD(dxf()))
        self.assertIn("DWG saved", cmd.dits[0])
        with open(os.path.join(self.donnees, "reglages.json"), encoding="utf-8") as fichier:
            self.assertEqual(json.load(fichier)["langue"], "en")

    def test_le_nom_propose_puis_retenu(self):
        self.choix = [self.dwg, self.dwg]
        for _ in range(2):
            self.lance(FauxLoriCAD(dxf(), titre="Plan : étage 1/2.lcad"))
        self.assertEqual(self.proposes[0][1], "Plan - étage 1-2.dwg")
        self.assertEqual(self.proposes[1], os.path.split(self.dwg))

    def test_un_autre_dessin_part_du_dernier_dossier(self):
        self.choix = [self.dwg, None]
        self.lance(FauxLoriCAD(dxf()))
        self.lance(FauxLoriCAD(dxf(), titre="Sans titre 2"))
        self.assertEqual(self.proposes[1], (self.plans, "Sans titre 2.dwg"))

    def test_des_reglages_abimes_ne_genent_pas(self):
        for abime in ("{", "[]", '{"dessins": 3, "dossier": 4}'):
            outils.ecris(os.path.join(self.donnees, "reglages.json"), abime)
            self.choix = [self.dwg]
            self.lance(FauxLoriCAD(dxf()))
            self.assert_dwg()

    def test_les_noms_de_fichier(self):
        propre = lambda titre: parcours.nom_propre(titre, "Dessin")
        self.assertEqual(propre("a.b.LCAD"), "a.b")
        self.assertEqual(propre("  CON.dwg"), "Dessin")
        self.assertEqual(propre("..."), "Dessin")
        self.assertEqual(propre('x<y>|"?.dxf'), "x-y----")
        self.assertEqual(len(propre("é" * 300)), 100)

    def test_une_extension_oubliee_est_ajoutee_sans_ecraser_en_silence(self):
        outils.ecris(os.path.join(self.plans, "plan.v2.dwg"), "ancien")
        self.choix = [os.path.join(self.plans, "plan.v2"), None]
        cmd, _ = self.lance(FauxLoriCAD(dxf()), FausseCommande(["Annuler"]))
        self.assertIn(("text", "Ce fichier existe déjà. Le remplacer ?"), cmd.formulaires[0][1])
        with open(os.path.join(self.plans, "plan.v2.dwg"), encoding="utf-8") as fichier:
            self.assertEqual(fichier.read(), "ancien")

    def test_sans_boite_windows_un_formulaire_demande_le_chemin(self):
        self.choix = [OSError("0x0002")]
        cmd, _ = self.lance(
            FauxLoriCAD(dxf()), FausseCommande([("Enregistrer", {"chemin": f'"{self.dwg}"'})])
        )
        self.assert_dwg()
        self.assertIn("DWG enregistré", cmd.dits[0])

    # ---- Ce qui n'a pas été gardé ----

    def test_les_remarques_utiles_sont_dites_une_fois_en_francais(self):
        notes = [
            "Rectangles were written as closed polylines.",
            "Hatches were written without the objects they follow (not associative).",
            "Images were written by the path of their file: keep the picture files with the drawing.",
            "2 external references written by name and saved path; their contents are not in this DXF, so reload them in the receiving drawing.",
            "Something new.",
        ]
        cmd, _ = self.lance(FauxLoriCAD(dxf(lignes(1)), notes=notes))
        self.assertEqual(len(cmd.dits), 4, cmd.dits)
        self.assertIn("hachures", cmd.dits[1])
        self.assertIn("fichiers à part", cmd.dits[2])
        self.assertIn("remarque de LoriCAD : Something new.", cmd.dits[3])
        self.assertEqual(cmd.formulaires, [], "rien de grave : pas de fenêtre")

    def test_les_champs_des_attributs_sont_annonces(self):
        note = "2 attributes held data fields, which the DXF file does not keep: written as the text shown."
        cmd, _ = self.lance(FauxLoriCAD(dxf(lignes(1)), notes=[note]))
        self.assertEqual(len(cmd.dits), 2, cmd.dits)
        self.assertIn("les champs des attributs sont devenus du texte simple", cmd.dits[1])

    def test_une_vraie_perte_ouvre_une_fenetre(self):
        perdu = "0\nACAD_PROXY_ENTITY\n5\n77\n100\nAcDbEntity\n8\n0\n100\nAcDbProxyEntity\n"
        cmd, _ = self.lance(FauxLoriCAD(dxf(perdu + texte("Chaudière", 1))))
        titre, elements, _ = cmd.formulaires[0]
        self.assertEqual(titre, "DWG enregistré, avec des différences")
        self.assertIn(("text", "Non gardé : 1 ACAD_PROXY_ENTITY sur 1."), elements)
        self.assertTrue(any("1 texte justifié" in e[1] for e in elements))

    # ---- L'autorisation ----

    def test_sans_dossier_autorise_la_marche_a_suivre_s_affiche(self):
        outils.ecris(self.dwg, "ancien")
        for message in (NON_AUTORISE.message, "That file is outside the folders the user approved. Ask..."):
            api = FauxLoriCAD(dxf(), refus=LoriCADError("path_denied", message))
            cmd, _ = self.lance(api)
            self.assertIn("autoriser un dossier", cmd.dits[0])
            self.assertIn(("value", "Dossier", os.path.join(self.donnees, "travail")), api.panneaux["autorisation"])
            self.assertIn("montre", api.appels)
        self.assertEqual(self.proposes, [], "aucun nom n'est demandé pour rien")
        self.assertTrue(os.path.isdir(os.path.join(self.donnees, "travail")), "il faut pouvoir le choisir")

    # ---- Les refus ----

    def refus(self, api, morceau, cmd=None):
        outils.ecris(self.dwg, "ancien")
        cmd, _ = self.lance(api, cmd)
        self.assertEqual(cmd.formulaires[-1][0], "Le DWG n'a pas été enregistré")
        self.assertIn(morceau, cmd.formulaires[-1][1][0][1])
        with open(self.dwg, encoding="utf-8") as fichier:
            self.assertEqual(fichier.read(), "ancien")

    def test_un_champ_dans_un_attribut(self):
        echec = {"code": "operation_failed", "message": 'this file cannot be used: attribute "DATE" holds a data field, which DXF export cannot keep yet; save as .lcad'}
        self.refus(FauxLoriCAD(dxf(), echec=echec), "L'attribut « DATE » contient un champ")

    def test_l_editeur_de_bloc_ouvert(self):
        self.refus(FauxLoriCAD(dxf(), libre=False), "L'éditeur de bloc est ouvert")

    def test_un_echec_de_l_export(self):
        echec = {"code": "operation_failed", "message": "disk full"}
        self.refus(FauxLoriCAD(dxf(), echec=echec), "disk full")

    def test_un_dxf_abime(self):
        self.refus(FauxLoriCAD("0\nSECTION\n"), "n'a pas pu lire le dessin")

    def test_sans_convertisseur(self):
        os.remove(self.exe)
        self.refus(FauxLoriCAD(dxf()), "Un antivirus")

    def test_un_convertisseur_que_windows_refuse(self):
        outils.ecris(self.exe, "pas un programme")
        self.refus(FauxLoriCAD(dxf()), "Windows a refusé")

    def test_un_convertisseur_qui_plante(self):
        # Un programme qui s'arrête sans compte rendu.
        shutil.copy(os.path.join(os.environ["WINDIR"], "System32", "whoami.exe"), self.exe)
        self.refus(FauxLoriCAD(dxf()), "s'est arrêtée sur une erreur")

    def test_un_travail_impossible_a_creer(self):
        outils.ecris(os.path.join(self.donnees, "travail"), "un fichier à la place")
        cmd = FausseCommande()
        parcours.Export(cmd, FauxLoriCAD(dxf()), self.donnees, self.plugin).lance()
        self.assertIn("dossier de travail", cmd.dits[0])

    # ---- Un fichier ouvert dans AutoCAD ----

    def test_fermer_le_fichier_puis_reessayer(self):
        outils.ecris(self.dwg, "ancien")
        ouvert = open(self.dwg, "rb")
        self.addCleanup(ouvert.close)

        def ferme():
            ouvert.close()
            return "Réessayer"

        api = FauxLoriCAD(dxf(lignes(1)))
        cmd, _ = self.lance(api, FausseCommande([ferme]))
        self.assertIn("sans doute AutoCAD", cmd.formulaires[0][1][1][1])
        self.assert_dwg()
        self.assertEqual(api.appels.count("files.export"), 1, "le dessin n'est exporté qu'une fois")

    def test_choisir_un_autre_nom(self):
        autre = os.path.join(self.plans, "autre.dwg")
        self.choix = [self.dwg, autre]
        outils.ecris(self.dwg, "ancien")
        with open(self.dwg, "rb"):
            self.lance(FauxLoriCAD(dxf(lignes(1))), FausseCommande(["Autre nom..."]))
        self.assert_dwg(autre)
        with open(self.dwg, encoding="utf-8") as fichier:
            self.assertEqual(fichier.read(), "ancien")

    # ---- Les annulations ----

    def test_annuler_la_fenetre_d_erreur_termine_la_commande(self):
        for reponse in ("Annuler", None):  # le bouton, puis Échap ou la croix
            self.choix = [self.dwg]
            outils.ecris(self.dwg, "ancien")
            with open(self.dwg, "rb"):
                cmd, annule = self.lance(FauxLoriCAD(dxf()), FausseCommande([(reponse, {})]))
            self.assertFalse(annule, "LoriCAD attend que la commande se termine")
            self.assertIn("annulé", cmd.dits[-1])

    def test_annuler_la_boite(self):
        self.choix = [None]
        cmd, _ = self.lance(FauxLoriCAD(dxf()))
        self.assertEqual(cmd.dits, ["Export DWG annulé : aucun fichier n'a été modifié."])
        self.assertEqual(os.listdir(self.plans), [])

    def test_echap_pendant_l_export(self):
        api = FauxLoriCAD(dxf(), attente=99)
        _, annule = self.lance(api, FausseCommande(echap_apres=2))
        self.assertTrue(annule)
        self.assertIn("operations.cancel", api.appels)

    def test_echap_pendant_la_conversion_arrete_le_convertisseur(self):
        # Un « convertisseur » qui dure : il note un fichier provisoire et attend.
        lent = (
            "import sys,time,os\n"
            "travail, cible = sys.argv[6], sys.argv[4]\n"
            "p = os.path.join(os.path.dirname(cible), '~export-dwg-123.tmp')\n"
            "open(os.path.join(travail, 'a-enlever.txt'), 'w', encoding='utf-8').write(p)\n"
            "open(p, 'w').close(); time.sleep(30)\n"
        )
        script = outils.ecris(os.path.join(self.base, "lent.py"), lent)
        vrai = parcours.subprocess.Popen
        faux = lambda commande, **o: vrai([sys.executable, script, *commande[1:]], **o)
        debut = time.monotonic()
        with mock.patch.object(parcours.subprocess, "Popen", faux):
            _, annule = self.lance(FauxLoriCAD(dxf()), FausseCommande(echap_apres=5))
        self.assertTrue(annule)
        self.assertLess(time.monotonic() - debut, 10)
        self.assertEqual(os.listdir(self.plans), [])

    # ---- Après un arrêt brutal ----

    def test_les_restes_sont_effaces_au_demarrage(self):
        atelier = parcours.Atelier(self.donnees)
        atelier.prepare()
        ancien = os.path.join(atelier.dossier, "0123456789ab")
        a_l_utilisateur = os.path.join(atelier.dossier, "à moi")
        os.mkdir(ancien)
        os.mkdir(a_l_utilisateur)
        reste = os.path.join(self.plans, "~export-dwg-42.tmp")
        for chemin in (reste, os.path.join(ancien, "verrou"), os.path.join(ancien, "plan.dxf")):
            outils.ecris(chemin, "x")
        outils.ecris(os.path.join(ancien, "a-enlever.txt"), reste)
        with atelier.ouvre() as en_cours:  # un autre LoriCAD travaille
            atelier.balaie()
            self.assertTrue(os.path.isdir(en_cours.dossier))
        self.assertEqual(os.listdir(atelier.dossier), ["à moi"])
        self.assertFalse(os.path.exists(reste))

    def test_une_note_trafiquee_n_efface_rien_d_autre(self):
        precieux = outils.ecris(os.path.join(self.plans, "précieux.dwg"), "x")
        outils.ecris(os.path.join(self.donnees, "a-enlever.txt"), precieux)
        parcours.enleve_provisoire(self.donnees)
        self.assertTrue(os.path.exists(precieux))


class Textes(unittest.TestCase):
    def test_les_deux_langues_disent_les_memes_choses(self):
        def forme(valeur):
            if isinstance(valeur, dict):
                return {k: forme(v) for k, v in valeur.items()}
            if isinstance(valeur, (list, tuple)):
                return [forme(v) for v in valeur]
            return sorted(set(__import__("re").findall(r"\{(\w+)\}", valeur)))

        self.assertEqual(forme(textes.FR), forme(textes.EN))

    def test_chaque_code_du_convertisseur_a_sa_phrase(self):
        source = ""
        for nom in ("main.rs", "pose.rs"):
            with open(os.path.join(outils.RACINE, "convertisseur", "src", nom), encoding="utf-8") as f:
                source += f.read()
        import re

        codes = set(re.findall(r'echec\(\s*"(\w+)"', source)) | {
            "disque_plein", "dossier_refuse", "dossier_absent", "ecriture", "cible_dossier",
            "cible_lecture_seule", "cible_ouverte",
        }
        for code in codes - {"usage"}:
            self.assertIn(code, textes.FR["erreurs"])
            self.assertIn(code, source)


if __name__ == "__main__":
    unittest.main()
