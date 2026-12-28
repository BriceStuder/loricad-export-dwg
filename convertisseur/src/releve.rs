//! Une lecture du DXF indépendante d'acadrust : seulement les types d'objets et
//! leur nombre. C'est le témoin auquel le DWG est comparé, pour qu'un objet
//! qu'acadrust ne saurait pas lire ne disparaisse pas sans un mot.

use std::collections::BTreeMap;

/// Ce que contient le DXF, d'après son texte seul.
#[derive(Debug, Default, PartialEq)]
pub struct Releve {
    /// Nombre d'objets par type, dans l'espace objet, les présentations et les blocs.
    pub types: BTreeMap<String, usize>,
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
    let mut sections = 0;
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
            match nom.as_str() {
                "EOF" if sections > 0 => return Ok(out),
                "EOF" => return Err("aucune section"),
                "SECTION" => {
                    attend_nom = true;
                    sections += 1;
                }
                "ENDSEC" => section.clear(),
                _ => {}
            }
            let objets = section == "ENTITIES" || section == "BLOCKS";
            if objets && !PARTIES.contains(&nom.as_str()) {
                *out.types.entry(nom).or_insert(0) += 1;
            }
        } else if code == 2 && attend_nom {
            section = String::from_utf8_lossy(valeur).to_ascii_uppercase();
            attend_nom = false;
        }
    }
    Err("la fin du fichier manque")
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
