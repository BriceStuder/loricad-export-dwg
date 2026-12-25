//! Le peu de JSON qu'il faut pour le compte rendu, sans dépendance de plus.

/// `texte` entre guillemets, en ASCII pur : la sortie se lit de la même façon
/// quel que soit l'encodage de la console.
pub fn chaine(texte: &str) -> String {
    let mut out = String::with_capacity(texte.len() + 2);
    out.push('"');
    for c in texte.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            ' '..='~' => out.push(c),
            _ => {
                for unite in c.encode_utf16(&mut [0; 2]) {
                    out.push_str(&format!("\\u{unite:04x}"));
                }
            }
        }
    }
    out.push('"');
    out
}

#[cfg(test)]
mod tests {
    use super::chaine;

    #[test]
    fn les_accents_guillemets_et_retours_sont_codes() {
        assert_eq!(chaine("a\"b\\c"), r#""a\"b\\c""#);
        assert_eq!(chaine("é\n"), r#""\u00e9\u000a""#);
        assert_eq!(chaine("😀"), r#""\ud83d\ude00""#);
    }
}
