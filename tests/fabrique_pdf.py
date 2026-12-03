"""Fabrique de petits PDF natifs pour les tests (aucune dépendance)."""

from pathlib import Path


def fabriquer_pdf(chemin: Path, pages: list[list[str]]) -> Path:
    """Écrit un PDF dont chaque page contient les lignes données, de haut en bas."""
    nb = len(pages)
    numeros_pages = [4 + 2 * i for i in range(nb)]
    kids = " ".join(f"{n} 0 R" for n in numeros_pages)
    objets = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {nb} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for numero, lignes in zip(numeros_pages, pages, strict=True):
        texte = " ".join(f"({ligne}) Tj T*" for ligne in lignes)
        flux = f"BT /F1 12 Tf 16 TL 72 770 Td {texte} ET".encode("latin-1")
        objets.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R >> >> "
            + f"/Contents {numero + 1} 0 R >>".encode()
        )
        objets.append(
            f"<< /Length {len(flux)} >>\nstream\n".encode() + flux + b"\nendstream"
        )

    sortie = b"%PDF-1.4\n"
    positions = []
    for numero, objet in enumerate(objets, start=1):
        positions.append(len(sortie))
        sortie += f"{numero} 0 obj\n".encode() + objet + b"\nendobj\n"
    debut_xref = len(sortie)
    sortie += f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n".encode()
    for position in positions:
        sortie += f"{position:010d} 00000 n \n".encode()
    sortie += (
        f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\n"
        f"startxref\n{debut_xref}\n%%EOF\n"
    ).encode()
    chemin.write_bytes(sortie)
    return chemin
