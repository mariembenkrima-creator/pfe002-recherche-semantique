"""Dépose un ou plusieurs documents (ticket MBKP0IA-19).

Utilisation :
    python scripts/deposer.py chemin/vers/fichier.pdf [autre_fichier.pdf ...]

Affiche pour chaque fichier son identifiant, son empreinte SHA-256,
et s'il était déjà déposé.
"""

import sys

from semsearch.ingestion.depot import deposer


def main() -> int:
    fichiers = sys.argv[1:]
    if not fichiers:
        print(__doc__)
        return 1

    for chemin in fichiers:
        try:
            fiche, deja_present = deposer(chemin)
        except OSError as erreur:
            print(f"ÉCHEC        {chemin} : {erreur}")
            continue
        etat = "déjà déposé" if deja_present else "nouveau"
        print(f"{etat:<12} {fiche.identifiant}  {fiche.nom_origine}")
        print(f"             SHA-256 : {fiche.sha256}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
