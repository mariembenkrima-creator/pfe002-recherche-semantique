"""Dépôt des documents (ticket MBKP0IA-19).

Chaque document déposé reçoit :
- son empreinte SHA-256, calculée sur le contenu du fichier ;
- un identifiant stable fondé sur cette empreinte (exigence EF-1).

L'original est copié tel quel, en lecture seule, dans data/depot/originaux/,
et sa fiche est ajoutée au registre data/depot/registre.json.
Un fichier au contenu identique n'est jamais enregistré deux fois.
"""

import hashlib
import json
import shutil
import stat
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

# Racine du projet : src/semsearch/ingestion/depot.py -> 3 dossiers au-dessus
RACINE = Path(__file__).resolve().parents[3]
DOSSIER_DEPOT = RACINE / "data" / "depot"
TAILLE_BLOC = 1024 * 1024  # on lit le fichier par morceaux de 1 Mo


@dataclass
class Document:
    """Fiche d'un document déposé."""

    identifiant: str
    sha256: str
    nom_origine: str
    extension: str
    taille_octets: int
    date_depot: str
    chemin_original: str


def calculer_sha256(chemin: Path) -> str:
    """Calcule l'empreinte SHA-256 d'un fichier, morceau par morceau."""
    empreinte = hashlib.sha256()
    with chemin.open("rb") as fichier:
        while bloc := fichier.read(TAILLE_BLOC):
            empreinte.update(bloc)
    return empreinte.hexdigest()


def identifiant_depuis_empreinte(sha256: str) -> str:
    """Identifiant stable : le même contenu donne toujours le même identifiant."""
    return "doc-" + sha256[:16]


def lire_registre(dossier: Path = DOSSIER_DEPOT) -> dict[str, dict]:
    """Lit le registre des documents déposés (vide s'il n'existe pas encore)."""
    chemin = dossier / "registre.json"
    if not chemin.exists():
        return {}
    return json.loads(chemin.read_text(encoding="utf-8"))


def _ecrire_registre(registre: dict[str, dict], dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(registre, ensure_ascii=False, indent=2)
    (dossier / "registre.json").write_text(texte, encoding="utf-8")


def deposer(chemin_fichier: Path | str, dossier: Path = DOSSIER_DEPOT):
    """Dépose un fichier. Renvoie (fiche, deja_present)."""
    source = Path(chemin_fichier)
    sha256 = calculer_sha256(source)
    identifiant = identifiant_depuis_empreinte(sha256)
    registre = lire_registre(dossier)

    # Déjà déposé : on renvoie la fiche existante, sans rien recopier
    if identifiant in registre:
        fiche = Document(**registre[identifiant])
        if fiche.sha256 != sha256:
            raise ValueError(f"collision d'identifiant : {identifiant}")
        return fiche, True

    # Nouveau document : copie fidèle de l'original, puis lecture seule
    extension = source.suffix.lower()
    chemin_relatif = f"originaux/{identifiant}{extension}"
    destination = dossier / chemin_relatif
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    destination.chmod(stat.S_IREAD)

    fiche = Document(
        identifiant=identifiant,
        sha256=sha256,
        nom_origine=source.name,
        extension=extension,
        taille_octets=source.stat().st_size,
        date_depot=datetime.now(UTC).isoformat(timespec="seconds"),
        chemin_original=chemin_relatif,
    )
    registre[identifiant] = asdict(fiche)
    _ecrire_registre(registre, dossier)
    return fiche, False


def verifier_original(identifiant: str, dossier: Path = DOSSIER_DEPOT) -> bool:
    """Vérifie que l'original conservé n'a pas été modifié depuis son dépôt."""
    fiche = Document(**lire_registre(dossier)[identifiant])
    return calculer_sha256(dossier / fiche.chemin_original) == fiche.sha256
