//! Les chemins des images et des références externes. LoriCAD écrit le DXF
//! dans un dossier de travail et y rend les chemins relatifs à ce dossier-là :
//! il faut les remettre d'aplomb pour le dossier du DWG, avec les mêmes règles
//! que LoriCAD (`loricad-files/src/xref/moved.rs`).

use std::path::{Component, Path, PathBuf};

/// `enregistre`, écrit pour un dessin du dossier `de`, tel qu'il doit être dans
/// un dessin du dossier `vers`. `None` : il reste comme il est (chemin complet,
/// adresse web, ou déjà bon).
pub fn deplace(enregistre: &str, de: &Path, vers: &Path) -> Option<String> {
    let texte = enregistre.trim();
    if texte.is_empty() || complet(texte) {
        return None;
    }
    let relatif = PathBuf::from(if cfg!(windows) {
        texte.to_owned()
    } else {
        texte.replace('\\', "/")
    });
    let ici = sans_points(&de.join(&relatif))?;
    // Un dessin jamais enregistré garde ses chemins tels quels : s'ils ne
    // mènent à rien depuis le dossier de travail mais sont bons depuis celui
    // du DWG, on n'y touche pas.
    if !ici.is_file() && vers.join(&relatif).is_file() {
        return None;
    }
    let nouveau = relatif_a(&ici, vers).unwrap_or(ici);
    let nouveau = nouveau.to_string_lossy().into_owned();
    (nouveau != texte).then_some(nouveau)
}

fn complet(texte: &str) -> bool {
    texte.as_bytes().get(1) == Some(&b':')
        || texte.starts_with(['/', '\\'])
        || texte.contains("://")
}

/// `chemin` sans `.` ni `..`, d'après son écriture seule.
fn sans_points(chemin: &Path) -> Option<PathBuf> {
    let mut out = PathBuf::new();
    for partie in chemin.components() {
        match partie {
            Component::CurDir => {}
            Component::ParentDir => {
                if !matches!(out.components().next_back(), Some(Component::Normal(_))) {
                    return None;
                }
                out.pop();
            }
            autre => out.push(autre.as_os_str()),
        }
    }
    Some(out)
}

fn meme(a: Component, b: Component) -> bool {
    if cfg!(windows) {
        a.as_os_str().to_string_lossy().to_lowercase()
            == b.as_os_str().to_string_lossy().to_lowercase()
    } else {
        a == b
    }
}

/// `fichier` vu de `dossier`, ou `None` s'ils n'ont pas de dossier commun
/// (autre disque, ou seulement la racine) : le chemin complet est alors plus sûr.
fn relatif_a(fichier: &Path, dossier: &Path) -> Option<PathBuf> {
    let dossier = sans_points(dossier)?;
    let a: Vec<Component> = fichier.components().collect();
    let b: Vec<Component> = dossier.components().collect();
    let commun = a.iter().zip(&b).take_while(|(x, y)| meme(**x, **y)).count();
    let partage = a[..commun]
        .iter()
        .any(|c| matches!(c, Component::Normal(_)));
    if !partage && commun < b.len() {
        return None;
    }
    let mut out = PathBuf::new();
    for _ in commun..b.len() {
        out.push("..");
    }
    for partie in &a[commun..] {
        out.push(partie.as_os_str());
    }
    Some(out)
}

/// Un dossier sans le `\\?\` que Windows met devant un chemin canonique.
pub fn simple(dossier: &Path) -> PathBuf {
    let texte = dossier.to_string_lossy();
    match (texte.strip_prefix(r"\\?\UNC\"), texte.strip_prefix(r"\\?\")) {
        (Some(partage), _) => PathBuf::from(format!(r"\\{partage}")),
        (None, Some(reste)) => PathBuf::from(reste),
        (None, None) => dossier.to_owned(),
    }
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;

    fn d(enregistre: &str, de: &str, vers: &str) -> Option<String> {
        deplace(enregistre, Path::new(de), Path::new(vers))
    }

    #[test]
    fn un_chemin_relatif_mene_au_meme_fichier() {
        let de = r"C:\Users\Zoé\AppData\travail";
        assert_eq!(
            d(r"..\..\plans\repère.png", de, r"C:\Users\Zoé\plans").as_deref(),
            Some("repère.png")
        );
        assert_eq!(
            d(r"..\..\plans\logo.png", de, r"C:\Users\Zoé\plans\envoi").as_deref(),
            Some(r"..\logo.png")
        );
        assert_eq!(
            d("logo.png", de, r"C:\Users\Zoé\plans").as_deref(),
            Some(r"..\AppData\travail\logo.png")
        );
    }

    #[test]
    fn sur_un_autre_disque_le_chemin_devient_complet() {
        assert_eq!(
            d(r"..\images\a.png", r"C:\u\t", r"D:\plans").as_deref(),
            Some(r"C:\u\images\a.png")
        );
    }

    #[test]
    fn un_chemin_complet_ou_vide_reste() {
        for garde in [
            r"D:\images\a.png",
            r"\\serveur\p\a.png",
            "",
            "https://x/a.png",
        ] {
            assert_eq!(d(garde, r"C:\u\t", r"D:\plans"), None, "{garde}");
        }
        assert_eq!(d(r"..\..\..\..\a.png", r"C:\u\t", r"C:\p"), None);
    }

    #[test]
    fn la_casse_ne_compte_pas() {
        assert_eq!(
            d(r"..\Plans\a.png", r"C:\U\t", r"c:\u\plans").as_deref(),
            Some("a.png")
        );
    }

    #[test]
    fn le_prefixe_long_est_retire() {
        assert_eq!(simple(Path::new(r"\\?\C:\a")), Path::new(r"C:\a"));
        assert_eq!(simple(Path::new(r"\\?\UNC\s\p")), Path::new(r"\\s\p"));
    }
}
