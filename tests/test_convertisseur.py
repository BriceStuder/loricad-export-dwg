"""Le convertisseur, tel que le plugin le lance : ``python -m unittest`` dans ce dossier."""

import os
import shutil
import stat
import subprocess
import tempfile
import unittest

import outils
from outils import dxf, ecris, lignes, texte


class Convertisseur(unittest.TestCase):
    def setUp(self):
        # Accents, espaces et apostrophe partout, comme chez l'utilisateur.
        # Chemin long : TEMP est parfois un nom court (RUNNER~1), voir les limites
        # connues dans DEVELOPPEMENT.md.
        self.base = os.path.realpath(tempfile.mkdtemp(prefix="export dwg été d'"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.travail = os.path.join(self.base, "travail")
        self.plans = os.path.join(self.base, "Plans à envoyer")
        os.mkdir(self.travail)
        os.mkdir(self.plans)
        self.dwg = os.path.join(self.plans, "Bâtiment n°1 – rez-de-chaussée.dwg")

    def convertis(self, contenu, sortie=None):
        entree = ecris(os.path.join(self.travail, "Bâtiment.dxf"), contenu)
        return outils.convertis(entree, sortie or self.dwg, self.travail)

    def refuse(self, code_attendu, contenu=None, sortie=None):
        """Le refus attendu, sans rien laisser derrière lui."""
        avant = sorted(os.listdir(self.plans))
        code, bilan = self.convertis(contenu or dxf(lignes(2)), sortie)
        self.assertEqual((code, bilan["etat"], bilan["code"]), (1, "erreur", code_attendu), bilan)
        self.assertEqual(sorted(os.listdir(self.plans)), avant)
        self.assertEqual(os.listdir(self.travail), ["Bâtiment.dxf"])

    def signature(self):
        with open(self.dwg, "rb") as fichier:
            return fichier.read(6)

    def test_un_dwg_2018_est_ecrit_et_rien_d_autre(self):
        code, bilan = self.convertis(dxf(lignes(3)))
        self.assertEqual((code, bilan["etat"], bilan["objets"], bilan["pertes"]), (0, "ok", 3, []))
        self.assertEqual(self.signature(), b"AC1032")
        self.assertEqual(os.listdir(self.plans), [os.path.basename(self.dwg)])
        self.assertEqual(os.listdir(self.travail), ["Bâtiment.dxf"])

    def test_un_dessin_vide_se_convertit(self):
        code, bilan = self.convertis(dxf())
        self.assertEqual((code, bilan["objets"]), (0, 0))
        self.assertEqual(self.signature(), b"AC1032")

    def test_un_dwg_existant_est_remplace(self):
        ecris(self.dwg, "ancien")
        self.assertEqual(self.convertis(dxf(lignes(1)))[0], 0)
        self.assertEqual(self.signature(), b"AC1032")

    def test_un_dxf_abime_laisse_le_dwg_existant(self):
        ecris(self.dwg, "ancien")
        entier = dxf(lignes(5))
        for abime in (entier[: len(entier) // 2], "n'importe quoi\n", entier.replace("0\nEOF\n", ""), "\0" * 500):
            self.refuse("dxf_illisible", abime)
            with open(self.dwg, encoding="utf-8") as fichier:
                self.assertEqual(fichier.read(), "ancien")

    def test_un_fichier_ouvert_ailleurs_n_est_pas_touche(self):
        ecris(self.dwg, "ancien")
        # AutoCAD garde le fichier ouvert sans permettre qu'on l'efface.
        with open(self.dwg, "rb"):
            self.refuse("cible_ouverte")
        with open(self.dwg, encoding="utf-8") as fichier:
            self.assertEqual(fichier.read(), "ancien")
        self.assertEqual(self.convertis(dxf(lignes(1)))[0], 0, "une fois fermé, il est remplacé")

    def test_un_fichier_protege_n_est_pas_touche(self):
        ecris(self.dwg, "ancien")
        os.chmod(self.dwg, stat.S_IREAD)
        self.addCleanup(lambda: os.path.exists(self.dwg) and os.chmod(self.dwg, stat.S_IWRITE))
        self.refuse("cible_lecture_seule")

    def test_un_nom_deja_pris_par_un_dossier(self):
        os.mkdir(self.dwg)
        self.refuse("cible_dossier")

    def test_un_dossier_absent(self):
        self.refuse("dossier_absent", sortie=os.path.join(self.base, "nulle part", "a.dwg"))

    @unittest.skipUnless(os.name == "nt", "droits de Windows")
    def test_un_dossier_ou_l_on_ne_peut_pas_ecrire(self):
        ici = os.path.join(self.base, "interdit")
        os.mkdir(ici)
        moi = os.environ["USERNAME"]
        icacls = lambda *a: subprocess.run(["icacls", ici, *a], capture_output=True, check=True)
        icacls("/deny", f"{moi}:(WD,AD)")
        self.addCleanup(lambda: icacls("/remove:d", moi))
        self.refuse("dossier_refuse", sortie=os.path.join(ici, "a.dwg"))
        self.assertEqual(os.listdir(ici), [])

    def test_un_objet_perdu_est_signale(self):
        perdu = "0\nACAD_PROXY_ENTITY\n5\n77\n100\nAcDbEntity\n8\n0\n100\nAcDbProxyEntity\n"
        code, bilan = self.convertis(dxf(lignes(2) + perdu))
        self.assertEqual(code, 0)
        self.assertEqual(bilan["pertes"], [{"type": "ACAD_PROXY_ENTITY", "dxf": 1, "dwg": 0}])

    def test_un_objet_impossible_a_ecrire_arrete_tout(self):
        self.refuse("conversion", dxf("0\nOBJETBIZARRE\n5\n77\n100\nAcDbEntity\n8\n0\n100\nAcDbBizarre\n"))

    def test_un_texte_justifie_mal_place_est_signale(self):
        self.assertEqual(self.convertis(dxf(texte("Chaudière", 1)))[1]["textes_decales"], 1)
        self.assertEqual(self.convertis(dxf(texte("Chaudière")))[1]["textes_decales"], 0)

    def test_les_mauvais_arguments(self):
        fini = subprocess.run([outils.EXE, "--dxf"], capture_output=True, check=False)
        self.assertEqual(fini.returncode, 1)
        self.assertIn(b'"code":"usage"', fini.stdout)

    def test_des_identifiants_en_double_ne_perdent_rien(self):
        _, bilan = self.convertis(dxf(lignes(1) * 40))
        self.assertEqual((bilan["pertes"], bilan["renumerotes"]), ([], 39))

    # ---- Images et références externes ----

    @unittest.skipUnless(os.name == "nt", "jonction de Windows")
    def test_un_dossier_de_travail_redirige(self):
        """AppData est parfois ailleurs que son nom ne le dit : LoriCAD calcule
        les chemins depuis le vrai dossier."""
        vrai = os.path.join(self.base, "un", "peu", "plus", "loin")
        os.makedirs(vrai)
        lien = os.path.join(self.base, "lien")
        subprocess.run(["cmd", "/c", "mklink", "/J", lien, vrai], capture_output=True, check=True)
        self.addCleanup(os.rmdir, lien)
        ecris(os.path.join(self.plans, "a.png"), "x")
        entree = ecris(os.path.join(lien, "d.dxf"), self.image(r"..\..\..\..\Plans à envoyer\a.png"))
        _, bilan = outils.convertis(entree, self.dwg, self.travail)
        self.assertEqual((bilan["liens"], bilan["introuvables"]), (1, []))

    def image(self, chemin):
        objet = f"0\nIMAGEDEF\n5\nA1\n100\nAcDbRasterImageDef\n90\n0\n1\n{chemin}\n10\n8\n20\n8\n11\n1\n21\n1\n280\n1\n281\n0\n"
        return dxf(lignes(1), "AC1024", objets=objet)

    def test_une_image_introuvable_est_signalee(self):
        _, bilan = self.convertis(self.image(r"..\Plans à envoyer\absente.png"))
        self.assertEqual((bilan["liens"], bilan["introuvables"]), (1, ["absente.png"]))

    def test_une_image_se_retrouve_depuis_le_dossier_du_dwg(self):
        ecris(os.path.join(self.plans, "repère.png"), "x")
        for ecrit in (r"..\Plans à envoyer\repère.png", r"..\Plans à envoyer\rep\U+00E8re.png"):
            _, bilan = self.convertis(self.image(ecrit))
            self.assertEqual((bilan["liens"], bilan["introuvables"]), (1, []), ecrit)
            with open(self.dwg, "rb") as fichier:
                self.assertNotIn("Plans".encode("utf-16-le"), fichier.read())


if __name__ == "__main__":
    unittest.main()
