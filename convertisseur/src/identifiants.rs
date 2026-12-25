//! Un identifiant (« handle ») par objet. Le LoriCAD du 24-12-2026 donne le même
//! à tous les objets qui dessinent les cotes dans certains dessins à fenêtres
//! de présentation : acadrust n'en garderait qu'un, sans le dire.

use std::borrow::Cow;
use std::collections::{HashMap, HashSet};

/// Un identifiant écrit dans le DXF.
struct Place {
    valeur: u64,
    debut: usize,
    fin: usize,
    /// Son droit à le garder : une fenêtre de présentation d'abord, puis un
    /// objet qui a un dictionnaire ou des réacteurs, que d'autres désignent.
    rang: u8,
    /// Où est écrit son dictionnaire d'extension, qui n'est qu'à un objet.
    dictionnaire: Option<(usize, usize)>,
}

/// Le DXF où chaque objet a son identifiant, et combien ont été renumérotés.
/// Les renumérotés perdent aussi le dictionnaire d'extension du gardien, copié
/// avec l'identifiant : AutoCAD le compterait comme une erreur sur chacun.
pub fn uniques(octets: Cow<'_, [u8]>) -> (Cow<'_, [u8]>, usize) {
    let places = releve(&octets);
    let mut gardiens: HashMap<u64, usize> = HashMap::new();
    for (i, place) in places.iter().enumerate() {
        let gardien = gardiens.entry(place.valeur).or_insert(i);
        if place.rang > places[*gardien].rang {
            *gardien = i;
        }
    }
    if gardiens.len() == places.len() {
        return (octets, 0);
    }
    let gardes: HashSet<usize> = gardiens.into_values().collect();
    let mut suivant = places.iter().map(|p| p.valeur).max().unwrap_or(0) + 1;
    let (mut out, mut pris, mut n) = (Vec::with_capacity(octets.len() + 64), 0, 0);
    for (i, place) in places.iter().enumerate() {
        if !gardes.contains(&i) {
            out.extend_from_slice(&octets[pris..place.debut]);
            out.extend_from_slice(format!("{suivant:X}").as_bytes());
            pris = place.fin;
            if let Some((debut, fin)) = place.dictionnaire {
                out.extend_from_slice(&octets[pris..debut]);
                pris = fin;
            }
            suivant += 1;
            n += 1;
        }
    }
    out.extend_from_slice(&octets[pris..]);
    (Cow::Owned(out), n)
}

fn releve(octets: &[u8]) -> Vec<Place> {
    let mut places: Vec<Place> = Vec::new();
    let mut debut = 0;
    let mut lignes = octets.split(|b| *b == b'\n').map(|ligne| {
        let ici = debut;
        debut += ligne.len() + 1;
        (ici, ligne)
    });
    let mut fenetre = false;
    // Début d'un dictionnaire dont on attend la fin.
    let mut ouvert: Option<usize> = None;
    // L'objet en cours n'a pas encore donné son identifiant.
    let mut attend = false;
    // Son identifiant est au bout de `places`.
    let mut lu = false;
    let mut en_tete = true;
    while let (Some((groupe, code)), Some((ici, valeur))) = (lignes.next(), lignes.next()) {
        match code.trim_ascii() {
            b"0" => {
                let nom = valeur.trim_ascii();
                // Dans l'en-tête, 5 est la valeur d'une variable.
                en_tete &= matches!(nom, b"SECTION" | b"ENDSEC");
                // Un style de cote a le sien en 105 ; son 5 est une flèche.
                attend = !en_tete && nom != b"DIMSTYLE";
                lu = false;
                ouvert = None;
                fenetre = nom == b"VIEWPORT";
            }
            b"5" if attend => {
                attend = false;
                let texte = valeur.trim_ascii();
                let decalage = valeur.len() - valeur.trim_ascii_start().len();
                let lisible = std::str::from_utf8(texte).ok();
                if let Some(v) = lisible.and_then(|t| u64::from_str_radix(t, 16).ok()) {
                    places.push(Place {
                        valeur: v,
                        debut: ici + decalage,
                        fin: ici + decalage + texte.len(),
                        rang: if fenetre { 2 } else { 0 },
                        dictionnaire: None,
                    });
                    lu = true;
                }
            }
            b"102" if lu => {
                if let Some(place) = places.last_mut() {
                    place.rang = place.rang.max(1);
                    match (valeur.trim_ascii(), ouvert.take()) {
                        (b"{ACAD_XDICTIONARY", _) => ouvert = Some(groupe),
                        (b"}", Some(debut)) => {
                            place.dictionnaire = Some((debut, ici + valeur.len() + 1));
                        }
                        _ => {}
                    }
                }
            }
            _ => {}
        }
    }
    places
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rendu(dxf: &str) -> (String, usize) {
        let (octets, n) = uniques(Cow::Borrowed(dxf.as_bytes()));
        (String::from_utf8(octets.into_owned()).unwrap(), n)
    }

    #[test]
    fn un_dxf_sain_reste_tel_quel() {
        let sain = "0\nSECTION\n2\nHEADER\n9\n$HANDSEED\n5\n2\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n0\nLINE\n5\n1\n0\nLINE\n5\n2\n0\nDIMSTYLE\n105\n3\n5\n1\n0\nENDSEC\n0\nEOF\n";
        assert_eq!(rendu(sain), (sain.to_owned(), 0));
    }

    #[test]
    fn les_doublons_sont_renumerotes_et_la_fenetre_garde_le_sien() {
        // Tel que LoriCAD l'écrit : le dictionnaire de la fenêtre sur chacun.
        let objet = |nom: &str, id: &str, dico: &str| {
            format!("0\r\n{nom}\r\n5\r\n{id}\r\n{dico}330\r\n1F\r\n")
        };
        let dico = "102\r\n{ACAD_XDICTIONARY\r\n360\r\n93\r\n102\r\n}\r\n";
        let tete = "0\r\nSECTION\r\n2\r\nENTITIES\r\n";
        let fin = "0\r\nDICTIONARY\r\n5\r\n93\r\n0\r\nEOF\r\n";
        let ligne = objet("LINE", "92", dico);
        let fenetre = objet("VIEWPORT", "92", dico);
        let (sortie, n) = rendu(&format!("{tete}{ligne}{fenetre}{ligne}{fin}"));
        assert_eq!(n, 2);
        let (a, b) = (objet("LINE", "94", ""), objet("LINE", "95", ""));
        assert_eq!(sortie, format!("{tete}{a}{fenetre}{b}{fin}"));
    }

    #[test]
    fn les_reacteurs_d_un_doublon_restent() {
        let deux = "0\nSECTION\n0\nLINE\n5\n1\n0\nLINE\n5\n1\n102\n{ACAD_REACTORS\n330\n7\n102\n}\n0\nEOF\n";
        let (sortie, n) = rendu(deux);
        assert_eq!((n, sortie), (1, deux.replacen("5\n1\n", "5\n2\n", 1)));
    }
}
