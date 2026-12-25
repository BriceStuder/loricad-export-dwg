//! Montre les références externes d'un DXF ou d'un DWG, pour comparer : `cargo run --example xrefs -- fichier...`
use acadrust::entities::EntityType;
use acadrust::{CadDocument, DwgReader, DxfReader};

fn lis(chemin: &str) -> CadDocument {
    if chemin.to_lowercase().ends_with(".dxf") {
        DxfReader::from_file(chemin)
            .and_then(DxfReader::read)
            .unwrap()
    } else {
        DwgReader::from_file(chemin).unwrap().read().unwrap()
    }
}

fn main() {
    for chemin in std::env::args().skip(1) {
        println!("== {chemin}");
        let document = lis(&chemin);
        for bloc in document.block_records.iter() {
            if bloc.flags.is_xref || bloc.flags.is_xref_overlay {
                println!(
                    "{:?} {:?} insert={:?}",
                    bloc.name, bloc.flags, bloc.insert_handles
                );
                println!(
                    "   chemin {:?} base {:?} entites {}",
                    bloc.xref_path,
                    bloc.base_point,
                    bloc.entity_handles.len()
                );
                for e in document.entities() {
                    if let EntityType::Insert(i) = e {
                        if i.block_name == bloc.name {
                            println!(
                                "   insertion calque {:?} en {:?} proprietaire {:?}",
                                i.common.layer, i.insert_point, i.common.owner_handle
                            );
                        }
                    }
                }
            }
        }
    }
}
