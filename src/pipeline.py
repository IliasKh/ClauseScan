"""Pipeline complet pour UN PDF : lecture/OCR -> chunks -> extraction -> base -> index.

Utilisé par l'application Streamlit (onglet « Ajouter un contrat »).
En ligne de commande : python -m src.pipeline data\\raw\\mon_contrat.pdf [--no-extract]
"""
import argparse
import json
import re
import time
from pathlib import Path
from typing import Callable, Optional

from src.chunking import build_chunks
from src.config import CHUNKS_PATH, CLAUSES_PATH, FAILURES_PATH, INDEX_PATH, PAGES_DIR, RAW
from src.extraction import extract_chunk
from src.ingest import extract_pages
from src.store import build_db

ProgressFn = Callable[[str, float], None]


def safe_name(filename: str) -> str:
    """Nom de document sûr : lettres, chiffres, _ et - uniquement."""
    stem = Path(filename).stem
    return re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "document"


def _load(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def process_pdf(
    pdf_path: Path, extract_clauses: bool = True, progress: Optional[ProgressFn] = None
) -> dict:
    pdf_path = Path(pdf_path)
    name = pdf_path.stem

    def report(stage: str, frac: float) -> None:
        if progress:
            progress(stage, frac)

    # 1) Lecture + OCR
    report("Lecture du PDF (texte / OCR) ...", 0.02)
    pages = extract_pages(pdf_path)
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    _save(PAGES_DIR / f"{name}.json", pages)
    n_ocr = sum(p["source"] == "ocr" for p in pages)

    # 2) Découpage par article (remplace l'ancienne version du même document)
    report("Découpage par article ...", 0.15)
    new_chunks = build_chunks(pages, name)
    _save(CHUNKS_PATH, [c for c in _load(CHUNKS_PATH) if c["doc"] != name] + new_chunks)
    INDEX_PATH.unlink(missing_ok=True)  # l'index sera reconstruit à la prochaine question

    # 3) Extraction des clauses par LLM (optionnelle)
    clauses = [c for c in _load(CLAUSES_PATH) if c["doc"] != name]
    new_clauses, errors = [], []
    if extract_clauses:
        total = max(len(new_chunks), 1)
        for i, chunk in enumerate(new_chunks, start=1):
            report(f"Extraction des clauses ({i}/{total}) ...", 0.2 + 0.72 * i / total)
            found, errs = extract_chunk(chunk)
            new_clauses.extend(c.model_dump() for c in found)
            errors.extend(f"{chunk['chunk_id']} | {e}" for e in errs)
            time.sleep(0.5)
    _save(CLAUSES_PATH, clauses + new_clauses)
    if errors:
        with FAILURES_PATH.open("a", encoding="utf-8") as f:
            f.write("\n".join(errors) + "\n")

    # 4) Base de données
    report("Mise à jour de la base ...", 0.95)
    build_db()
    report("Terminé", 1.0)
    return {
        "doc": name,
        "pages": len(pages),
        "pages_ocr": n_ocr,
        "chunks": len(new_chunks),
        "clauses": len(new_clauses),
        "erreurs": len(errors),
    }


def delete_document(name: str) -> None:
    """Retire un document des chunks, clauses, pages et de la base."""
    _save(CHUNKS_PATH, [c for c in _load(CHUNKS_PATH) if c["doc"] != name])
    _save(CLAUSES_PATH, [c for c in _load(CLAUSES_PATH) if c["doc"] != name])
    (PAGES_DIR / f"{name}.json").unlink(missing_ok=True)
    (RAW / f"{name}.pdf").unlink(missing_ok=True)
    INDEX_PATH.unlink(missing_ok=True)
    build_db()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--no-extract", action="store_true", help="Ne pas extraire les clauses (mode rapide)")
    args = ap.parse_args()
    rep = process_pdf(
        Path(args.pdf),
        extract_clauses=not args.no_extract,
        progress=lambda s, f: print(f"[{f:4.0%}] {s}"),
    )
    print(rep)


if __name__ == "__main__":
    main()
