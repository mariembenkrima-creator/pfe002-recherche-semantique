"""Ingère un ou plusieurs PDF natifs : dépôt puis extraction du texte (MBKP0IA-20).

Utilisation :
    python scripts/ingerer.py chemin/vers/document.pdf [autre.pdf ...]

Pour chaque fichier : dépôt (empreinte et identifiant), extraction du texte,
puis enregistrement dans data/depot/textes/<identifiant>.json.
Le journal est affiché et ajouté à data/journal/ingestion.log.
"""

import json
import logging
import sys
from dataclasses import asdict

from semsearch.ingestion.depot import DOSSIER_DEPOT, RACINE, deposer
from semsearch.ingestion.extraction_pdf import extraire_pdf_natif

FICHIER_JOURNAL = RACINE / "data" / "journal" / "ingestion.log"
DOSSIER_TEXTES = DOSSIER_DEPOT / "textes"


def configurer_journal() -> None:
    FICHIER_JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(FICHIER_JOURNAL, encoding="utf-8"),
        ],
    )


def main() -> int:
    fichiers = sys.argv[1:]
    if not fichiers:
        print(__doc__)
        return 1
    configurer_journal()
    DOSSIER_TEXTES.mkdir(parents=True, exist_ok=True)

    for chemin in fichiers:
        if not chemin.lower().endswith(".pdf"):
            print(
                f"IGNORÉ  {chemin} : seuls les PDF sont pris en charge pour l'instant"
            )
            continue
        fiche, _ = deposer(chemin)
        extrait = extraire_pdf_natif(DOSSIER_DEPOT / fiche.chemin_original)
        resultat = {"identifiant": fiche.identifiant, **asdict(extrait)}
        resultat["nb_caracteres"] = extrait.nb_caracteres
        destination = DOSSIER_TEXTES / f"{fiche.identifiant}.json"
        texte = json.dumps(resultat, ensure_ascii=False, indent=2)
        destination.write_text(texte, encoding="utf-8")
        print(f"         -> {destination.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
