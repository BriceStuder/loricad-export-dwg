"""Fabrique ``dist/Export-DWG-<version>.lcplugin`` :

    python outils/sources.py             (une fois par clone)
    cargo build --release --locked       (dans convertisseur/)
    python outils/fabrique.py [dossier du SDK de LoriCAD]

Le paquet contient le plugin, le convertisseur, son code source avec la
correction d'acadrust, et la licence de chaque bibliothèque utilisée."""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(RACINE, "plugin")
CONV = os.path.join(RACINE, "convertisseur")
DIST = os.path.join(RACINE, "dist")
SDK = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, "sdk")


def lis(*chemin):
    with open(os.path.join(*chemin), encoding="utf-8", errors="replace") as fichier:
        return fichier.read()


def bibliotheques():
    """Les paquets liés à l'exe Windows, d'après cargo."""
    arbre = subprocess.run(
        ["cargo", "tree", "--offline", "--prefix", "none", "-e", "normal", "-f", "{p}",
         "--target", "x86_64-pc-windows-msvc"],
        cwd=CONV, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    utilises = {tuple(l.split()[:2]) for l in arbre.splitlines() if l.strip()}
    donnees = json.loads(subprocess.run(
        ["cargo", "metadata", "--offline", "--format-version", "1"],
        cwd=CONV, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout)
    for p in sorted(donnees["packages"], key=lambda p: p["name"]):
        if (p["name"], "v" + p["version"]) in utilises and p["name"] != "convertisseur-dwg":
            yield p


def licences(vers):
    os.makedirs(vers)
    liste = ["Bibliothèques contenues dans bin/windows-x64/convertisseur-dwg.exe", ""]
    for p in bibliotheques():
        source = os.path.dirname(p["manifest_path"])
        textes = [
            f for f in sorted(glob.glob(os.path.join(source, "*")))
            if os.path.isfile(f) and re.match(r"(licen[sc]e|copying|copyright|notice|third_party)", os.path.basename(f), re.I)
        ]
        if not textes and not p["license"]:
            raise SystemExit(f"{p['name']} : aucune licence")
        nom = f"{p['name']}-{p['version']}"
        liste.append(f"{nom} : {p['license']} - {p.get('repository') or 'crates.io'}")
        if not textes:
            liste.append("    (pas de texte dans le paquet : voir l'adresse)")
            print("sans texte de licence :", nom, p["license"])
            continue
        with open(os.path.join(vers, nom + ".txt"), "w", encoding="utf-8", newline="\r\n") as f:
            f.write(f"{nom} : {p['license']}\n{', '.join(p['authors'])}\n")
            for t in textes:
                f.write(f"\n===== {os.path.basename(t)} =====\n\n{lis(t)}\n")
    rust = subprocess.run(["rustc", "--print", "sysroot"], capture_output=True, text=True, check=True).stdout.strip()
    liste += ["", "Bibliothèque standard de Rust : MIT OR Apache-2.0 - https://github.com/rust-lang/rust"]
    for nom in ("COPYRIGHT", "LICENSE-MIT", "LICENSE-APACHE"):
        for t in glob.glob(os.path.join(rust, "share", "doc", "rust*", nom)) + glob.glob(os.path.join(rust, "share", "doc", "rust", nom)):
            shutil.copy(t, os.path.join(vers, f"rust-{nom}.txt"))
            break
        else:
            if nom != "COPYRIGHT":  # selon les versions de Rust, il n'est pas livré
                raise SystemExit(f"Rust : {nom} introuvable (rustup component add rustfmt)")
    with open(os.path.join(vers, "LISTE.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(liste) + "\n")


def main():
    version = re.search(r'^version = "(.*)"', lis(PLUGIN, "plugin.toml"), re.M).group(1)
    exe = os.path.join(CONV, "target", "release", "convertisseur-dwg.exe")
    if not os.path.isfile(exe) or not os.path.isdir(os.path.join(SDK, "loricad")):
        raise SystemExit("Lancez d'abord outils/sources.py, puis cargo build --release --locked")
    sources = glob.glob(os.path.join(CONV, "src", "*.rs")) + [os.path.join(CONV, "Cargo.toml")]
    if os.path.getmtime(exe) < max(map(os.path.getmtime, sources)):
        raise SystemExit("Le convertisseur est plus ancien que son code : cargo build --release --locked")

    ici = os.path.join(DIST, "export-dwg")
    shutil.rmtree(ici, ignore_errors=True)
    os.makedirs(ici)
    for nom in ("plugin.toml", "main.py", "parcours.py", "textes.py", "windows.py", "icon.png", "README.md"):
        shutil.copy(os.path.join(PLUGIN, nom), ici)
    shutil.copy(os.path.join(RACINE, "LICENSE"), ici)
    os.makedirs(os.path.join(ici, "bin", "windows-x64"))
    shutil.copy(exe, os.path.join(ici, "bin", "windows-x64"))
    os.makedirs(os.path.join(ici, "secours", "loricad"))
    shutil.copy(os.path.join(SDK, "loricad", "__init__.py"), os.path.join(ici, "secours", "loricad"))
    code = os.path.join(ici, "sources", "convertisseur")
    shutil.copytree(os.path.join(CONV, "src"), os.path.join(code, "src"))
    shutil.copytree(os.path.join(CONV, "correctifs"), os.path.join(code, "correctifs"))
    for nom in ("Cargo.toml", "Cargo.lock", "LISEZMOI.md"):
        shutil.copy(os.path.join(CONV, nom), code)
    shutil.copytree(os.path.join(CONV, ".cargo"), os.path.join(code, ".cargo"))
    licences(os.path.join(ici, "licences"))

    paquet = os.path.join(DIST, f"Export-DWG-{version}.lcplugin")
    with zipfile.ZipFile(paquet, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dossier, _, fichiers in os.walk(ici):
            for f in sorted(fichiers):
                chemin = os.path.join(dossier, f)
                z.write(chemin, os.path.relpath(chemin, ici).replace("\\", "/"))
        n = len(z.namelist())
    print(f"{paquet} : {n} fichiers, {os.path.getsize(paquet) / 1e6:.1f} Mo")


main()
