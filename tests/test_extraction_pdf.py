"""Tests de l'extraction de texte des PDF natifs (ticket MBKP0IA-20)."""

import logging

from semsearch.ingestion.extraction_pdf import (
    est_en_ordre_visuel,
    extraire_pdf_natif,
    remettre_en_ordre_logique,
)
from tests.fabrique_pdf import fabriquer_pdf

EN_TETE = "MINISTERE DES AFFAIRES SOCIALES - CIRCULAIRE 12"


def pdf_de_dix_pages(dossier):
    pages = [
        [
            EN_TETE,
            f"Article {k}",
            f"Contenu de la page {k} sur la procedure.",
            "Les demandes sont deposees au service du personnel.",
            "Le dossier comprend une copie de la carte d identite.",
            "Le delai de traitement est de quinze jours.",
            f"Page {k}/10",
        ]
        for k in range(1, 11)
    ]
    return fabriquer_pdf(dossier / "circulaire.pdf", pages)


def test_dix_pages_dans_l_ordre(tmp_path):
    # Critère 1 : les dix pages sont extraites, dans l'ordre
    resultat = extraire_pdf_natif(pdf_de_dix_pages(tmp_path))

    assert len(resultat.pages) == 10
    for numero, page in enumerate(resultat.pages, start=1):
        assert f"Contenu de la page {numero} sur la procedure." in page


def test_en_tetes_et_pieds_retires(tmp_path):
    # Critère 2 : en-tête répété et « Page k/10 » retirés, mais listés
    resultat = extraire_pdf_natif(pdf_de_dix_pages(tmp_path))

    assert EN_TETE in resultat.lignes_retirees
    assert "Page 3/10" in resultat.lignes_retirees
    assert EN_TETE not in resultat.texte
    assert "Page 3/10" not in resultat.texte
    assert "Article 3" in resultat.texte  # le contenu, lui, est gardé


def test_nombre_de_caracteres_journalise(tmp_path, caplog):
    # Critère 3 : le nombre de caractères extraits est journalisé
    with caplog.at_level(logging.INFO, logger="semsearch.ingestion"):
        resultat = extraire_pdf_natif(pdf_de_dix_pages(tmp_path))

    assert f"{resultat.nb_caracteres} caractères extraits" in caplog.text


def test_mots_arabes_remis_dans_l_ordre():
    assert remettre_en_ordre_logique(".النشرة هذه في المبين") == "المبين في هذه النشرة."


def test_passage_latin_garde_son_ordre():
    ligne = "المعنونة ST/SGB/1997/5 العام الأمين نشرة"
    attendu = "نشرة الأمين العام ST/SGB/1997/5 المعنونة"
    assert remettre_en_ordre_logique(ligne) == attendu


def test_detection_de_l_ordre_visuel():
    visuel = [[".النشرة هذه في المبين", ".الكوارث مخاطر من للحد"]]
    logique = [["المبين في هذه النشرة.", "للحد من مخاطر الكوارث."]]
    assert est_en_ordre_visuel(visuel)
    assert not est_en_ordre_visuel(logique)
