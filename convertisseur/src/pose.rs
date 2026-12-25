//! La mise en place du DWG vérifié : une copie à côté de la cible, puis un
//! renommage. Un DWG existant reste entier tant que le nouveau n'est pas
//! complet sur le même disque.

use std::fs::{self, File};
use std::io::{self, Write};
use std::path::{Path, PathBuf};

/// Pourquoi le DWG n'a pas pu être mis en place : un code que le plugin traduit.
#[derive(Debug)]
pub struct Echec {
    pub code: &'static str,
    pub detail: String,
}

/// Ce que l'erreur `e` veut dire quand on écrit dans le dossier de la cible.
fn dossier(e: &io::Error) -> Echec {
    let code = match (e.kind(), e.raw_os_error()) {
        (_, Some(39 | 112)) | (io::ErrorKind::StorageFull, _) => "disque_plein",
        (io::ErrorKind::PermissionDenied, _) | (_, Some(19)) => "dossier_refuse",
        (io::ErrorKind::NotFound, _) => "dossier_absent",
        _ => "ecriture",
    };
    Echec {
        code,
        detail: e.to_string(),
    }
}

/// La même question quand on remplace la cible, son dossier acceptant l'écriture.
fn cible(e: &io::Error, vers: &Path) -> Echec {
    let protegee = fs::metadata(vers).is_ok_and(|m| m.permissions().readonly());
    let code = if vers.is_dir() {
        "cible_dossier"
    } else if protegee {
        "cible_lecture_seule"
    } else if e.kind() == io::ErrorKind::PermissionDenied
        || matches!(e.raw_os_error(), Some(5 | 32 | 33 | 1224))
    {
        "cible_ouverte"
    } else {
        "ecriture"
    };
    Echec {
        code,
        detail: e.to_string(),
    }
}

/// Le fichier provisoire à côté de `vers`, noté dans `travail` avant d'exister
/// pour que le plugin puisse l'enlever si ce programme est arrêté net.
fn provisoire(vers: &Path) -> PathBuf {
    vers.with_file_name(format!("~export-dwg-{}.tmp", std::process::id()))
}

pub fn pose(octets: &[u8], vers: &Path, travail: &Path) -> Result<(), Echec> {
    let voisin = provisoire(vers);
    let note = travail.join("a-enlever.txt");
    fs::write(&note, voisin.to_string_lossy().as_bytes()).map_err(|e| dossier(&e))?;
    let resultat = copie(octets, &voisin).and_then(|()| remplace(&voisin, vers));
    if resultat.is_err() {
        let _ = fs::remove_file(&voisin);
    }
    let _ = fs::remove_file(&note);
    resultat
}

fn copie(octets: &[u8], voisin: &Path) -> Result<(), Echec> {
    let mut fichier = File::create(voisin).map_err(|e| dossier(&e))?;
    fichier
        .write_all(octets)
        .and_then(|()| fichier.sync_all())
        .map_err(|e| dossier(&e))
}

fn remplace(voisin: &Path, vers: &Path) -> Result<(), Echec> {
    // Un fichier protégé en écriture l'est pour une raison : on ne passe pas outre.
    if fs::metadata(vers).is_ok_and(|m| m.permissions().readonly()) {
        let refus = io::Error::from(io::ErrorKind::PermissionDenied);
        return Err(cible(&refus, vers));
    }
    fs::rename(voisin, vers).map_err(|e| cible(&e, vers))
}
