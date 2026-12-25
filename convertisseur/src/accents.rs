//! Les caractères écrits en code (`\U+00E9` pour « é ») dans un DXF 2007 ou
//! plus récent. AutoCAD les affiche en lisant un DXF, mais les montre tels
//! quels dans un DWG, et acadrust ne les traduit que dans les DXF plus anciens.

use std::borrow::Cow;

/// Le premier format dont le texte est en UTF-8.
const UTF8: &[u8] = b"AC1021";

/// Le DXF avec de vrais caractères à la place des codes. Un DXF d'avant 2007
/// n'est pas touché : acadrust s'en charge.
pub fn vrais(octets: &[u8]) -> Cow<'_, [u8]> {
    if version(octets).is_none_or(|v| v < UTF8) {
        return Cow::Borrowed(octets);
    }
    remplace(octets, false)
}

/// `texte` sans aucun code : pour un chemin, où `\` n'échappe rien.
pub fn chemin(texte: &str) -> String {
    String::from_utf8_lossy(&remplace(texte.as_bytes(), true)).into_owned()
}

fn version(octets: &[u8]) -> Option<&[u8]> {
    let mut lignes = octets.split(|b| *b == b'\n').map(|l| l.trim_ascii());
    // L'en-tête vient en premier : inutile de chercher plus loin.
    lignes.by_ref().take(4_000).find(|l| *l == b"$ACADVER")?;
    lignes.nth(1)
}

/// Le caractère codé au début de `suite` (`U+00E9…`), s'il y en a un.
fn code(suite: &[u8]) -> Option<char> {
    let chiffres = suite.strip_prefix(b"U+")?.get(..4)?;
    let texte = std::str::from_utf8(chiffres).ok()?;
    let valeur = u32::from_str_radix(texte, 16).ok()?;
    // Un caractère de commande casserait la ligne du DXF.
    char::from_u32(valeur).filter(|c| *c as u32 >= 0x80)
}

fn remplace(octets: &[u8], partout: bool) -> Cow<'_, [u8]> {
    let mut out: Vec<u8> = Vec::new();
    let (mut pris, mut i) = (0, 0);
    while let Some(saut) = octets[i..].iter().position(|b| *b == b'\\') {
        i += saut;
        if let Some(c) = code(&octets[i + 1..]) {
            out.extend_from_slice(&octets[pris..i]);
            out.extend_from_slice(c.encode_utf8(&mut [0; 4]).as_bytes());
            i += 7;
            pris = i;
        } else if !partout && octets.get(i + 1) == Some(&b'\\') {
            // `\\` est une barre écrite dans un texte : ce qui suit est du texte.
            i += 2;
        } else {
            i += 1;
        }
    }
    if pris == 0 {
        return Cow::Borrowed(octets);
    }
    out.extend_from_slice(&octets[pris..]);
    Cow::Owned(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dxf(version: &str, texte: &str) -> String {
        format!(
            "0\r\nSECTION\r\n2\r\nHEADER\r\n9\r\n$ACADVER\r\n1\r\n{version}\r\n1\r\n{texte}\r\n"
        )
    }

    #[test]
    fn un_dxf_2007_recoit_de_vrais_accents() {
        for v in ["AC1021", "AC1024", "AC1032"] {
            let avant = dxf(v, r"V\U+00E9rifi\U+00E9\Ppar");
            assert_eq!(
                &*vrais(avant.as_bytes()),
                dxf(v, r"Vérifié\Ppar").as_bytes()
            );
        }
    }

    #[test]
    fn un_dxf_2000_reste_comme_il_est() {
        let avant = dxf("AC1015", r"V\U+00E9rifi");
        assert_eq!(&*vrais(avant.as_bytes()), avant.as_bytes());
    }

    #[test]
    fn une_barre_ecrite_et_un_faux_code_restent() {
        for garde in [r"C:\\U+00E9", r"\U+00", r"\U+zzzz", r"\U+000A", r"fin\"] {
            let avant = dxf("AC1021", garde);
            assert_eq!(&*vrais(avant.as_bytes()), avant.as_bytes(), "{garde}");
        }
    }

    #[test]
    fn dans_un_chemin_la_barre_n_echappe_rien() {
        assert_eq!(chemin(r"images\\U+00E8re.png"), r"images\ère.png");
        assert_eq!(chemin(r"images\a.png"), r"images\a.png");
        assert_eq!(chemin(r"..\..\\U+00E9"), r"..\..\é");
    }
}
