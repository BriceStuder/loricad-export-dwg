//! Une lecture du DXF indépendante d'acadrust : seulement les types d'objets et
//! leur nombre. C'est le témoin auquel le DWG est comparé, pour qu'un objet
//! qu'acadrust ne saurait pas lire ne disparaisse pas sans un mot.

use std::collections::{BTreeMap, BTreeSet};

/// Ce que contient le DXF, d'après son texte seul.
#[derive(Debug, Default, PartialEq)]
pub struct Releve {
    /// Nombre d'objets par type, dans l'espace objet, les présentations et les blocs.
    pub types: BTreeMap<String, usize>,
    /// Rang, parmi les blocs du DXF, des références externes déchargées.
    pub dechargees: BTreeSet<usize>,
    /// Identifiants des images dont la délimitation cache l'intérieur, qu'acadrust
    /// ne lit pas dans un DXF.
    pub inversees: BTreeSet<u64>,
}

/// Parties d'un objet, et non des objets : elles se comptent avec lui.
const PARTIES: &[&str] = &[
    "VERTEX", "SEQEND", "ATTRIB", "BLOCK", "ENDBLK", "SECTION", "ENDSEC",
];

/// Relève les types, ou dit pourquoi le fichier n'est pas un DXF entier.
pub fn releve(octets: &[u8]) -> Result<Releve, &'static str> {
    if octets.starts_with(b"AutoCAD Binary DXF") {
        return Err("DXF binaire");
    }
    let octets = octets.strip_prefix(b"\xEF\xBB\xBF").unwrap_or(octets);
    let mut lignes = octets.split(|b| *b == b'\n').map(|l| l.trim_ascii());
    let mut out = Releve::default();
    let (mut section, mut attend_nom) = (String::new(), false);
    let (mut sections, mut blocs, mut dans_bloc) = (0, 0, false);
    // L'image en cours : son identifiant, une fois lu.
    let mut image: Option<u64> = None;
    while let Some(code) = lignes.next() {
        let Some(valeur) = lignes.next() else {
            return Err("le fichier est coupé");
        };
        let code = std::str::from_utf8(code).ok();
        let Some(code) = code.and_then(|c| c.parse::<i32>().ok()) else {
            return Err("un code de groupe est illisible");
        };
        if code == 0 {
            let nom = String::from_utf8_lossy(valeur).to_ascii_uppercase();
            dans_bloc = nom == "BLOCK";
            image = (nom == "IMAGE").then_some(0);
            match nom.as_str() {
                "EOF" if sections > 0 => return Ok(out),
                "EOF" => return Err("aucune section"),
                "SECTION" => {
                    attend_nom = true;
                    sections += 1;
                }
                "ENDSEC" => section.clear(),
                "BLOCK" => blocs += 1,
                _ => {}
            }
            let objets = section == "ENTITIES" || section == "BLOCKS";
            if objets && !PARTIES.contains(&nom.as_str()) {
                *out.types.entry(nom).or_insert(0) += 1;
            }
        } else if code == 2 && attend_nom {
            section = String::from_utf8_lossy(valeur).to_ascii_uppercase();
            attend_nom = false;
        } else if code == 71 && dans_bloc && valeur == b"1" {
            // Le marqueur d'AutoCAD et de LoriCAD pour « déchargée ».
            out.dechargees.insert(blocs - 1);
        } else if let Some(id) = image.as_mut() {
            match code {
                5 => {
                    let texte = String::from_utf8_lossy(valeur);
                    *id = u64::from_str_radix(&texte, 16).unwrap_or(0);
                }
                290 if valeur == b"1" => {
                    out.inversees.insert(*id);
                }
                _ => {}
            }
        }
    }
    Err("la fin du fichier manque")
}

/// Les noms (dans l'ordre du fichier) des blocs, pour retrouver `dechargees`.
pub fn noms_des_blocs(octets: &[u8]) -> Vec<Vec<u8>> {
    let mut lignes = octets.split(|b| *b == b'\n').map(|l| l.trim_ascii());
    let mut out: Vec<Vec<u8>> = Vec::new();
    let mut attend = false;
    while let (Some(code), Some(valeur)) = (lignes.next(), lignes.next()) {
        match code {
            b"0" => {
                attend = valeur.eq_ignore_ascii_case(b"BLOCK");
                if attend {
                    out.push(Vec::new());
                }
            }
            b"2" if attend => {
                if let Some(nom) = out.last_mut() {
                    *nom = valeur.to_vec();
                }
                attend = false;
            }
            _ => {}
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    const PETIT: &str = "0\nSECTION\n2\nBLOCKS\n0\nBLOCK\n2\nA\n0\nLINE\n8\n0\n0\nENDBLK\n0\nBLOCK\n2\nX\n71\n1\n0\nENDBLK\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n0\nLINE\n8\n0\n0\nINSERT\n66\n1\n0\nATTRIB\n1\nx\n0\nSEQEND\n0\nENDSEC\n0\nEOF\n";

    #[test]
    fn les_objets_des_blocs_comptent_et_pas_les_parties() {
        let r = releve(PETIT.as_bytes()).unwrap();
        assert_eq!(r.types["LINE"], 2);
        assert_eq!(r.types["INSERT"], 1);
        assert_eq!(r.types.len(), 2);
        assert_eq!(releve(PETIT.replace('\n', "\r\n").as_bytes()).unwrap(), r);
    }

    #[test]
    fn une_reference_dechargee_se_retrouve_par_son_nom() {
        let r = releve(PETIT.as_bytes()).unwrap();
        assert_eq!(r.dechargees.iter().copied().collect::<Vec<_>>(), [1]);
        assert_eq!(
            noms_des_blocs(PETIT.as_bytes()),
            [b"A".to_vec(), b"X".to_vec()]
        );
    }

    #[test]
    fn une_delimitation_inversee_se_retrouve_par_son_identifiant() {
        let image = |id: &str, sens: &str| format!("0\nIMAGE\n5\n{id}\n290\n{sens}\n");
        let deux = image("1F", "0") + &image("2A", "     1");
        let texte = PETIT.replacen("0\nINSERT", &(deux + "0\nINSERT"), 1);
        let r = releve(texte.as_bytes()).unwrap();
        assert_eq!(r.inversees.iter().copied().collect::<Vec<_>>(), [0x2A]);
    }

    #[test]
    fn un_fichier_coupe_ou_autre_est_refuse() {
        let coupe = &PETIT.as_bytes()[..PETIT.len() - 20];
        assert!(releve(coupe).is_err());
        for faux in [
            &b""[..],
            b"bonjour\ntout le monde\n",
            b"0\nEOF\n",
            b"AutoCAD Binary DXF\r\n",
        ] {
            assert!(releve(faux).is_err(), "{faux:?}");
        }
    }
}
