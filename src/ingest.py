"""Étapes 1-2 : lecture des PDF (texte natif, sinon OCR).

Entrée  : data/raw/*.pdf
Sortie  : data/processed/pages/<nom_du_pdf>.json
Usage   : python -m src.ingest
"""
import io
import json
from pathlib import Path

import pymupdf  # PyMuPDF
import pytesseract
from PIL import Image

from src.config import PAGES_DIR, RAW, TESSERACT_CMD

if Path(TESSERACT_CMD).exists():
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

MIN_CHARS_NATIVE = 50  # en dessous, on considère que la page est une image


def ocr_page(page) -> str:
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img, lang="fra")


def extract_pages(pdf_path: Path) -> list[dict]:
    doc = pymupdf.open(pdf_path)
    pages = []
    for i, page in enumerate(doc, start=1):
        text = page.get_text()
        source = "native"
        if len(text.strip()) < MIN_CHARS_NATIVE:
            try:
                text = ocr_page(page)
                source = "ocr"
            except Exception as e:  # Tesseract absent, langue manquante...
                print(f"  [!] OCR impossible (page {i}) : {e}")
                source = "empty"
        pages.append({"page": i, "text": text, "source": source})
    return pages


def main() -> None:
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(RAW.glob("*.pdf"))
    if not pdfs:
        print(f"Aucun PDF trouvé dans {RAW}. Ajoute tes contrats dans data\\raw\\.")
        return
    for pdf in pdfs:
        print(f"Lecture de {pdf.name} ...")
        pages = extract_pages(pdf)
        out = PAGES_DIR / f"{pdf.stem}.json"
        out.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
        n_ocr = sum(p["source"] == "ocr" for p in pages)
        n_empty = sum(p["source"] == "empty" for p in pages)
        print(f"  {len(pages)} pages | {n_ocr} via OCR | {n_empty} vides -> {out.name}")


if __name__ == "__main__":
    main()
