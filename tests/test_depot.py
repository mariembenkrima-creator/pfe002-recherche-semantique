"""Tests du dépôt de documents (ticket MBKP0IA-19)."""

import hashlib
import stat

from semsearch.ingestion.depot import deposer, lire_registre, verifier_original

CONTENU = b"%PDF-1.7 document administratif de test"


def creer_fichier(dossier, nom, contenu=CONTENU):
    chemin = dossier / nom
    chemin.write_bytes(contenu)
    return chemin


def test_depot_renvoie_identifiant_et_empreinte(tmp_path):
    # Critère 1 : on reçoit un identifiant et l'empreinte SHA-256
    source = creer_fichier(tmp_path, "circulaire.pdf")
    fiche, deja_present = deposer(source, dossier=tmp_path / "depot")

    assert fiche.sha256 == hashlib.sha256(CONTENU).hexdigest()
    assert fiche.identifiant == "doc-" + fiche.sha256[:16]
    assert deja_present is False


def test_redepot_ne_cree_pas_de_doublon(tmp_path):
    # Critère 2 : le même fichier déposé deux fois n'est enregistré qu'une fois
    source = creer_fichier(tmp_path, "circulaire.pdf")
    depot = tmp_path / "depot"
    premiere, _ = deposer(source, dossier=depot)
    seconde, deja_present = deposer(source, dossier=depot)

    assert deja_present is True
    assert seconde.identifiant == premiere.identifiant
    assert len(lire_registre(depot)) == 1
    assert len(list((depot / "originaux").iterdir())) == 1


def test_meme_contenu_sous_un_autre_nom_est_reconnu(tmp_path):
    # Le doublon est détecté par le contenu, pas par le nom du fichier
    depot = tmp_path / "depot"
    deposer(creer_fichier(tmp_path, "a.pdf"), dossier=depot)
    _, deja_present = deposer(creer_fichier(tmp_path, "copie de a.pdf"), dossier=depot)

    assert deja_present is True


def test_deux_contenus_differents_donnent_deux_identifiants(tmp_path):
    depot = tmp_path / "depot"
    fiche_a, _ = deposer(creer_fichier(tmp_path, "a.pdf", b"%PDF A"), dossier=depot)
    fiche_b, _ = deposer(creer_fichier(tmp_path, "b.pdf", b"%PDF B"), dossier=depot)

    assert fiche_a.identifiant != fiche_b.identifiant
    assert len(lire_registre(depot)) == 2


def test_original_conserve_non_modifie(tmp_path):
    # Critère 3 : l'original reste consultable, identique et en lecture seule
    source = creer_fichier(tmp_path, "circulaire.pdf")
    depot = tmp_path / "depot"
    fiche, _ = deposer(source, dossier=depot)

    original = depot / "originaux" / f"{fiche.identifiant}.pdf"
    assert original.read_bytes() == CONTENU
    assert verifier_original(fiche.identifiant, dossier=depot)
    assert not original.stat().st_mode & stat.S_IWRITE
