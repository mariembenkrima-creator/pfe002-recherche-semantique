"""Extraction du texte d'un PDF natif (ticket MBKP0IA-20).

- Le texte est lu page par page, dans l'ordre des pages.
- Les en-têtes et pieds de page répétés sont retirés et listés.
- Les lignes arabes stockées en « ordre visuel » sont remises dans l'ordre de lecture.
- Le nombre de caractères extraits est journalisé pour chaque document.
"""

import logging
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium

journal = logging.getLogger("semsearch.ingestion")

LIGNES_SURVEILLEES = 3  # lignes du haut et du bas de chaque page examinées
SEUIL_REPETITION = 0.5  # répétée sur au moins la moitié des pages
LETTRE_ARABE = re.compile(r"[\u0621-\u064A]")  # lettres arabes, de hamza à ya
LETTRE_LATINE = re.compile(r"[A-Za-zÀ-ÿ]")
PONCTUATION_FINALE = ".،:؛!؟"
NUMERO_DE_PAGE = re.compile(
    r"^(page|صفحة)\s*\d+(\s*(/|sur|de|of|من)\s*\d+)?$", re.IGNORECASE
)


@dataclass
class TexteExtrait:
    """Résultat de l'extraction d'un document."""

    pages: list[str]
    lignes_retirees: list[str]
    ordre_arabe_corrige: bool
    methode: str = "pdf-natif"

    @property
    def texte(self) -> str:
        return "\n\n".join(self.pages)

    @property
    def nb_caracteres(self) -> int:
        return len(self.texte)


# ---------- Lecture des pages ----------


def lire_lignes_par_page(chemin: Path) -> list[list[str]]:
    """Renvoie, pour chaque page dans l'ordre, la liste de ses lignes non vides."""
    document = pdfium.PdfDocument(str(chemin))
    try:
        pages = []
        for page in document:
            texte = page.get_textpage().get_text_range()
            pages.append(
                [ligne.strip() for ligne in texte.splitlines() if ligne.strip()]
            )
        return pages
    finally:
        document.close()


# ---------- En-têtes et pieds de page ----------


def signature(ligne: str) -> str:
    """Remplace les nombres par #, pour que « Page 2/10 » et « Page 3/10 » se ressemblent."""
    return re.sub(r"\d+", "#", ligne)


def zones_haut_bas(lignes: list[str]) -> list[str]:
    """Les premières et dernières lignes d'une page, où vivent en-têtes et pieds."""
    return lignes[:LIGNES_SURVEILLEES] + lignes[-LIGNES_SURVEILLEES:]


def reperer_repetitions(pages: list[list[str]]) -> set[str]:
    """Lignes répétées en haut ou en bas d'au moins la moitié des pages.

    Une ligne avec des lettres doit être répétée à l'identique (« ST/SGB/2010/7 »).
    Une ligne sans lettre, ou un numéro de page, peut varier par ses nombres
    (« 2/10 », « Page 3/10 »).
    """
    if len(pages) < 3:
        return set()
    compteur = Counter()
    for lignes in pages:
        compteur.update({cle_repetition(ligne) for ligne in zones_haut_bas(lignes)})
    minimum = max(2, SEUIL_REPETITION * len(pages))
    return {cle for cle, nombre in compteur.items() if nombre >= minimum}


def cle_repetition(ligne: str) -> str:
    """Clé de comparaison : la ligne exacte, ou sa signature si elle n'a pas de lettre.

    Les morceaux sont triés : « 18-00275 3/129 » et « 4/129 18-00275 » (pages paires
    et impaires) donnent la même clé.
    """
    a_des_lettres = LETTRE_LATINE.search(ligne) or LETTRE_ARABE.search(ligne)
    if a_des_lettres and not NUMERO_DE_PAGE.match(ligne):
        return ligne
    return " ".join(sorted(signature(ligne).split()))


def retirer_repetitions(pages: list[list[str]]) -> tuple[list[list[str]], list[str]]:
    """Retire les en-têtes et pieds répétés. Renvoie (pages nettoyées, lignes retirées)."""
    repetitions = reperer_repetitions(pages)
    pages_nettoyees, retirees = [], []
    for lignes in pages:
        haut_bas = set(zones_haut_bas(lignes))
        gardees = []
        for ligne in lignes:
            if ligne in haut_bas and cle_repetition(ligne) in repetitions:
                if ligne not in retirees:
                    retirees.append(ligne)
            else:
                gardees.append(ligne)
        pages_nettoyees.append(gardees)
    return pages_nettoyees, retirees


# ---------- Ordre de lecture de l'arabe ----------


def est_ligne_arabe(ligne: str) -> bool:
    return len(LETTRE_ARABE.findall(ligne)) > len(LETTRE_LATINE.findall(ligne))


def est_en_ordre_visuel(pages: list[list[str]]) -> bool:
    """Indice : en ordre visuel, le point final se retrouve en DÉBUT de ligne."""
    lignes = [ligne for page in pages for ligne in page if est_ligne_arabe(ligne)]
    debut = sum(ligne[0] in PONCTUATION_FINALE for ligne in lignes)
    fin = sum(ligne[-1] in PONCTUATION_FINALE for ligne in lignes)
    return debut > fin


def remettre_en_ordre_logique(ligne: str) -> str:
    """Inverse l'ordre des mots arabes d'une ligne, sans retourner les passages latins."""
    groupes: list[tuple[bool, list[str]]] = []
    for mot in ligne.split():
        latin = bool(LETTRE_LATINE.search(mot)) and not LETTRE_ARABE.search(mot)
        if groupes and groupes[-1][0] == latin:
            groupes[-1][1].append(mot)
        else:
            groupes.append((latin, [mot]))
    resultat = []
    for latin, mots in reversed(groupes):
        if latin:
            resultat.extend(mots)
        else:
            for mot in reversed(mots):
                # le point collé au début du mot appartient à la fin de la phrase
                debut = len(mot) - len(mot.lstrip(PONCTUATION_FINALE))
                if 0 < debut < len(mot):
                    resultat.append(mot[debut:] + mot[:debut])
                else:
                    resultat.append(mot)
    return " ".join(resultat)


# ---------- Point d'entrée ----------


def extraire_pdf_natif(chemin: Path | str) -> TexteExtrait:
    """Extrait le texte d'un PDF natif, page par page, et journalise le résultat."""
    chemin = Path(chemin)
    pages = lire_lignes_par_page(chemin)
    pages, retirees = retirer_repetitions(pages)

    ordre_corrige = est_en_ordre_visuel(pages)
    if ordre_corrige:
        pages = [
            [
                remettre_en_ordre_logique(lg) if est_ligne_arabe(lg) else lg
                for lg in page
            ]
            for page in pages
        ]

    resultat = TexteExtrait(
        pages=["\n".join(lignes) for lignes in pages],
        lignes_retirees=retirees,
        ordre_arabe_corrige=ordre_corrige,
    )
    journal.info(
        "%s : %d pages, %d caractères extraits, %d en-têtes/pieds retirés%s",
        chemin.name,
        len(resultat.pages),
        resultat.nb_caracteres,
        len(retirees),
        ", ordre arabe corrigé" if ordre_corrige else "",
    )
    return resultat
