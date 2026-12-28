//! Convertit le DXF écrit par LoriCAD en DWG 2018 (AC1032).
//!
//! ```text
//! convertisseur-dwg --dxf entree.dxf --dwg sortie.dwg --travail dossier
//! ```
//!
//! Le DWG est fabriqué en mémoire, relu, comparé au DXF, puis seulement mis en
//! place. Le compte rendu est un objet JSON sur la sortie standard ; le code de
//! retour est 0 si le DWG est en place, 1 sinon.

mod accents;
mod chemins;
mod identifiants;
mod json;
mod pose;
mod releve;

use std::collections::BTreeMap;
use std::io::Cursor;
use std::path::{Path, PathBuf};
use std::process::ExitCode;

use acadrust::entities::attribute_definition::{HorizontalAlignment, VerticalAlignment};
use acadrust::entities::raster_image::ImageDisplayFlags;
use acadrust::entities::text::{TextHorizontalAlignment, TextVerticalAlignment};
use acadrust::entities::EntityType;
use acadrust::objects::ObjectType;
use acadrust::{CadDocument, DwgReader, DwgWriter, DxfReader, DxfVersion};

use pose::Echec;

/// AutoCAD 2018 et suivants. Le DXF de LoriCAD est en 2000 ou 2007 : sans ce
/// choix, acadrust garderait la version du DXF, où des choses se perdent.
const VERSION: DxfVersion = DxfVersion::AC1032;
/// Au début de tout DWG 2018.
const SIGNATURE: &[u8] = b"AC1032";
/// acadrust descend récursivement dans les objets.
const PILE: usize = 64 * 1024 * 1024;

fn echec(code: &'static str, detail: impl Into<String>) -> Echec {
    Echec {
        code,
        detail: detail.into(),
    }
}

/// Ce qui a été fait, pour le compte rendu.
struct Bilan {
    objets: usize,
    /// Type, nombre dans le DXF, nombre dans le DWG relu.
    pertes: Vec<(String, usize, usize)>,
    /// Textes, attributs et cotes dont le contenu n'est plus le même.
    textes_changes: usize,
    textes_decales: usize,
    /// Images et références externes, et celles dont le fichier est introuvable.
    liens: usize,
    introuvables: Vec<String>,
    /// Objets dont l'identifiant était déjà pris (voir `identifiants`).
    renumerotes: usize,
}

impl Bilan {
    fn json(&self) -> String {
        let pertes: Vec<String> = self
            .pertes
            .iter()
            .map(|(t, a, b)| format!("{{\"type\":{},\"dxf\":{a},\"dwg\":{b}}}", json::chaine(t)))
            .collect();
        let absents: Vec<String> = self.introuvables.iter().map(|c| json::chaine(c)).collect();
        format!(
            "{{\"etat\":\"ok\",\"objets\":{},\"pertes\":[{}],\"textes_changes\":{},\"textes_decales\":{},\"liens\":{},\"introuvables\":[{}],\"renumerotes\":{}}}",
            self.objets,
            pertes.join(","),
            self.textes_changes,
            self.textes_decales,
            self.liens,
            absents.join(","),
            self.renumerotes
        )
    }
}

struct Demande {
    dxf: PathBuf,
    dwg: PathBuf,
    travail: PathBuf,
}

fn demande() -> Option<Demande> {
    let (mut dxf, mut dwg, mut travail) = (None, None, None);
    let mut args = std::env::args_os().skip(1);
    while let Some(nom) = args.next() {
        let valeur = Some(PathBuf::from(args.next()?));
        match nom.to_str()? {
            "--dxf" => dxf = valeur,
            "--dwg" => dwg = valeur,
            "--travail" => travail = valeur,
            _ => return None,
        }
    }
    Some(Demande {
        dxf: dxf?,
        dwg: dwg?,
        travail: travail?,
    })
}

/// Le nom sous lequel un type se compte, le même des deux côtés.
fn famille(nom: &str) -> &str {
    match nom {
        "MINSERT" => "INSERT",
        "MLEADER" => "MULTILEADER",
        n if n.contains("DIMENSION") => "DIMENSION",
        n => n,
    }
}

fn nom(entite: &EntityType) -> String {
    let nom = entite.as_entity().entity_type();
    famille(nom).to_owned()
}

fn compte(document: &CadDocument) -> BTreeMap<String, usize> {
    let mut out = BTreeMap::new();
    for entite in document.entities() {
        *out.entry(nom(entite)).or_insert(0) += 1;
    }
    out
}

/// Le contenu de tout ce qui se lit, trié, pour comparer avant et après.
fn textes(document: &CadDocument) -> Vec<String> {
    let mut out = Vec::new();
    let multiligne = |m: Option<&str>| m.unwrap_or_default().to_owned();
    for entite in document.entities() {
        match entite {
            EntityType::Text(t) => out.push(format!("T {}", t.value)),
            EntityType::MText(t) => out.push(format!("M {}", t.value)),
            EntityType::AttributeDefinition(a) => out.push(format!(
                "D {} {} {}",
                a.tag,
                a.default_value,
                multiligne(a.embedded_mtext.as_ref().map(|m| m.value.as_str()))
            )),
            EntityType::Insert(i) => out.extend(i.attributes.iter().map(|a| {
                format!(
                    "A {} {} {}",
                    a.tag,
                    a.value,
                    multiligne(a.embedded_mtext.as_ref().map(|m| m.value.as_str()))
                )
            })),
            EntityType::Dimension(d) => {
                let base = d.base();
                out.push(format!(
                    "C {} {} {:?}",
                    base.style_name, base.text, base.user_text
                ));
            }
            _ => {}
        }
    }
    out.sort();
    out
}

/// Les textes et attributs justifiés dont le DXF ne donne pas le vrai point de
/// départ (il répète le point de justification, comme le LoriCAD d'avant le
/// correctif « dxf-accents-justified »). AutoCAD le recalcule en lisant un DXF,
/// mais pas en lisant un DWG : ces textes seront décalés. « En bas » à gauche ne
/// compte pas : sans jambage, les deux points sont vraiment le même.
fn decales(document: &CadDocument) -> usize {
    let mut n = 0;
    for entite in document.entities() {
        match entite {
            EntityType::Text(t) => {
                let justifie = t.horizontal_alignment != TextHorizontalAlignment::Left
                    || matches!(
                        t.vertical_alignment,
                        TextVerticalAlignment::Middle | TextVerticalAlignment::Top
                    );
                let meme = t.alignment_point == Some(t.insertion_point);
                n += usize::from(justifie && meme && !t.value.trim().is_empty());
            }
            EntityType::Insert(i) => {
                for a in &i.attributes {
                    let justifie = a.horizontal_alignment != HorizontalAlignment::Left
                        || matches!(
                            a.vertical_alignment,
                            VerticalAlignment::Middle | VerticalAlignment::Top
                        );
                    let meme = a.alignment_point == a.insertion_point;
                    // Un attribut multiligne se place par son texte multiligne.
                    let simple = a.embedded_mtext.is_none() && !a.value.trim().is_empty();
                    n += usize::from(justifie && meme && simple);
                }
            }
            _ => {}
        }
    }
    n
}

/// Combien de lignes de `avant` (trié) manquent dans `apres` (trié).
fn manquants(avant: &[String], apres: &[String]) -> usize {
    let (mut j, mut n) = (0, 0);
    for ligne in avant {
        while j < apres.len() && apres[j] < *ligne {
            j += 1;
        }
        if j < apres.len() && apres[j] == *ligne {
            j += 1;
        } else {
            n += 1;
        }
    }
    n
}

/// Remet les chemins des images et des xrefs d'aplomb pour le dossier du DWG.
fn liens(document: &mut CadDocument, de: &Path, vers: &Path) -> (usize, Vec<String>) {
    let (mut nombre, mut absents) = (0, Vec::new());
    let mut un = |chemin: &mut String| {
        if chemin.is_empty() {
            return;
        }
        nombre += 1;
        *chemin = accents::chemin(chemin);
        if let Some(nouveau) = chemins::deplace(chemin, de, vers) {
            *chemin = nouveau;
        }
        if !chemin.contains("://") && !vers.join(chemin.as_str()).is_file() {
            absents.push(chemin.clone());
        }
    };
    for objet in document.objects.values_mut() {
        if let ObjectType::ImageDefinition(image) = objet {
            un(&mut image.file_name);
        }
    }
    for bloc in document.block_records.iter_mut() {
        if bloc.flags.is_xref || bloc.flags.is_xref_overlay {
            un(&mut bloc.xref_path);
        }
    }
    absents.sort();
    (nombre, absents)
}

/// Une image tournée se montre, comme dans LoriCAD : sans ce réglage, que ses
/// DXF laissaient éteint, AutoCAD n'en dessine que le cadre.
fn images(document: &mut CadDocument) {
    for entite in document.entities_mut() {
        if let EntityType::RasterImage(image) = entite {
            image.flags |= ImageDisplayFlags::SHOW_NOT_ALIGNED;
        }
    }
}

fn lis_dwg(octets: Vec<u8>) -> Result<CadDocument, String> {
    DwgReader::from_stream(Cursor::new(octets))
        .read()
        .map_err(|e| e.to_string())
}

fn convertis(demande: &Demande) -> Result<Bilan, Echec> {
    let brut = std::fs::read(&demande.dxf).map_err(|e| echec("dxf_illisible", e.to_string()))?;
    let (octets, renumerotes) = identifiants::uniques(accents::vrais(&brut));
    let octets = octets.into_owned();
    let temoin = releve::releve(&octets).map_err(|e| echec("dxf_illisible", e))?;
    let mut document = DxfReader::from_reader(Cursor::new(octets))
        .and_then(DxfReader::read)
        .map_err(|e| echec("dxf_illisible", e.to_string()))?;

    let parent = |p: &Path| chemins::simple(p.parent().unwrap_or(Path::new("")));
    // LoriCAD a rendu les chemins relatifs au dossier réel du DXF, qui n'est pas
    // toujours celui qu'on lui a nommé (AppData redirigé, lien, jonction).
    let ici = std::fs::canonicalize(&demande.dxf).unwrap_or_else(|_| demande.dxf.clone());
    let (nombre, introuvables) = liens(&mut document, &parent(&ici), &parent(&demande.dwg));
    images(&mut document);
    document.version = VERSION;

    let dwg = DwgWriter::write_to_vec(&document).map_err(|e| echec("conversion", e.to_string()))?;
    if !dwg.starts_with(SIGNATURE) {
        return Err(echec("verification", "ce n'est pas un DWG 2018"));
    }
    let relu = lis_dwg(dwg.clone()).map_err(|e| echec("verification", e))?;

    let mut attendus: BTreeMap<String, usize> = BTreeMap::new();
    for (nom, n) in &temoin.types {
        *attendus.entry(famille(nom).to_owned()).or_insert(0) += n;
    }
    let obtenus = compte(&relu);
    let pertes: Vec<_> = attendus
        .iter()
        .map(|(nom, n)| (nom.clone(), *n, obtenus.get(nom).copied().unwrap_or(0)))
        .filter(|(_, avant, apres)| apres < avant)
        .collect();
    let objets = attendus.values().sum();
    if objets > 0 && obtenus.values().sum::<usize>() == 0 {
        return Err(echec("verification", "le DWG relu est vide"));
    }
    let bilan = Bilan {
        objets,
        pertes,
        textes_decales: decales(&document),
        textes_changes: manquants(&textes(&document), &textes(&relu)),
        liens: nombre,
        introuvables,
        renumerotes,
    };
    pose::pose(&dwg, &demande.dwg, &demande.travail)?;
    Ok(bilan)
}

/// `convertis` sur un fil à grande pile, une panique devenant une erreur.
fn lance(demande: Demande) -> Result<Bilan, Echec> {
    std::panic::set_hook(Box::new(|_| {}));
    std::thread::Builder::new()
        .stack_size(PILE)
        .spawn(move || convertis(&demande))
        .map_err(|e| echec("interne", e.to_string()))?
        .join()
        .unwrap_or_else(|cause| {
            let texte = cause
                .downcast_ref::<String>()
                .cloned()
                .or_else(|| cause.downcast_ref::<&str>().map(|s| (*s).to_owned()));
            Err(echec("interne", texte.unwrap_or_default()))
        })
}

fn main() -> ExitCode {
    let resultat = match demande() {
        Some(demande) => lance(demande),
        None => Err(echec(
            "usage",
            "convertisseur-dwg --dxf entree.dxf --dwg sortie.dwg --travail dossier",
        )),
    };
    match resultat {
        Ok(bilan) => {
            println!("{}", bilan.json());
            ExitCode::SUCCESS
        }
        Err(e) => {
            println!(
                "{{\"etat\":\"erreur\",\"code\":{},\"detail\":{}}}",
                json::chaine(e.code),
                json::chaine(&e.detail)
            );
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn les_manquants_se_comptent_avec_leurs_doubles() {
        let l = |t: &[&str]| t.iter().map(|s| (*s).to_owned()).collect::<Vec<_>>();
        assert_eq!(manquants(&l(&["a", "a", "b"]), &l(&["a", "b", "c"])), 1);
        assert_eq!(manquants(&l(&["a"]), &l(&["a", "a"])), 0);
        assert_eq!(manquants(&l(&["b"]), &l(&[])), 1);
    }

    #[test]
    fn les_cotes_font_une_seule_famille() {
        for n in ["DIMENSION", "DIMENSION_LINEAR", "ARC_DIMENSION"] {
            assert_eq!(famille(n), "DIMENSION");
        }
        assert_eq!(famille("LINE"), "LINE");
    }
    /// Ce que le convertisseur réparait lui-même avant acadrust 0.7.0.
    #[test]
    fn une_delimitation_inversee_et_une_xref_dechargee_arrivent_dans_le_dwg() {
        use acadrust::entities::raster_image::ClipMode;
        let xref = |nom: &str, dechargee: u8| {
            format!("0\nBLOCK\n8\n0\n2\n{nom}\n70\n4\n71\n{dechargee}\n10\n0\n20\n0\n30\n0\n3\n{nom}\n1\n{nom}.dwg\n0\nENDBLK\n8\n0\n")
        };
        let image = |id: &str, inversee: u8| {
            format!("0\nIMAGE\n5\n{id}\n100\nAcDbEntity\n8\n0\n100\nAcDbRasterImage\n13\n8\n23\n8\n70\n7\n280\n1\n71\n1\n91\n2\n14\n1\n24\n1\n14\n4\n24\n4\n290\n{inversee}\n")
        };
        let dxf = format!(
            "0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1024\n0\nENDSEC\n0\nSECTION\n2\nBLOCKS\n{}{}0\nENDSEC\n0\nSECTION\n2\nENTITIES\n{}{}0\nENDSEC\n0\nEOF\n",
            xref("chargee", 0), xref("dechargee", 1), image("2A", 1), image("2B", 0),
        );
        let mut document = DxfReader::from_reader(Cursor::new(dxf.into_bytes()))
            .and_then(DxfReader::read)
            .unwrap();
        document.version = VERSION;
        let relu = lis_dwg(DwgWriter::write_to_vec(&document).unwrap()).unwrap();
        let mut inversees: Vec<_> = relu
            .entities()
            .filter_map(|e| match e {
                EntityType::RasterImage(i) => Some(i.clip_boundary.clip_mode == ClipMode::Inside),
                _ => None,
            })
            .collect();
        inversees.sort_unstable();
        assert_eq!(inversees, [false, true]);
        for (nom, attendu) in [("chargee", false), ("dechargee", true)] {
            let bloc = relu.block_records.iter().find(|b| b.name == nom).unwrap();
            assert_eq!(bloc.flags.is_xref_unloaded, attendu, "{nom}");
        }
    }
}
