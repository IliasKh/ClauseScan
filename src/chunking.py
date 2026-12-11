"""Étape 3 : découpage du texte par article.

Entrée  : data/processed/pages/*.json
Sortie  : data/processed/chunks.json
Usage   : python -m src.chunking
"""
import json
import re

from src.config import CHUNKS_PATH, PAGES_DIR

# Adapte cette regex à la numérotation de TES contrats
# ("Article 12", "ARTICLE 12", "Art. 12" ...).
ARTICLE_RE = re.compile(r"^\s*(?:article|art\.?)\s*(\d+)", re.IGNORECASE)
MAX_CHARS = 1500
MIN_CHARS = 40


def split_articles(pages: list[dict], doc_name: str) -> list[dict]:
    chunks: list[dict] = []
    current = {"article": "Préambule", "page": pages[0]["page"] if pages else 1, "lines": []}

    def flush() -> None:
        text = "\n".join(current["lines"]).strip()
        if len(text) >= MIN_CHARS:
            chunks.append(
                {"doc": doc_name, "article": current["article"], "page": current["page"], "text": text}
            )

    for p in pages:
        for line in p["text"].split("\n"):
            m = ARTICLE_RE.match(line)
            if m:
                flush()
                current = {"article": f"Article {m.group(1)}", "page": p["page"], "lines": [line]}
            else:
                current["lines"].append(line)
    flush()
    return chunks


def fallback_by_page(pages: list[dict], doc_name: str) -> list[dict]:
    """Si aucun 'Article N' n'est détecté : un chunk par page."""
    return [
        {"doc": doc_name, "article": f"Page {p['page']}", "page": p["page"], "text": p["text"].strip()}
        for p in pages
        if len(p["text"].strip()) >= MIN_CHARS
    ]


def split_long(chunk: dict, max_chars: int = MAX_CHARS) -> list[dict]:
    if len(chunk["text"]) <= max_chars:
        return [chunk]
    parts, buf = [], ""
    for line in chunk["text"].split("\n"):
        if buf and len(buf) + len(line) + 1 > max_chars:
            parts.append(buf)
            buf = line
        else:
            buf = f"{buf}\n{line}" if buf else line
    if buf:
        parts.append(buf)
    return [{**chunk, "text": t} for t in parts]


def build_chunks(pages: list[dict], doc_name: str) -> list[dict]:
    chunks = split_articles(pages, doc_name)
    if len(chunks) <= 1 and len(pages) > 1:
        chunks = fallback_by_page(pages, doc_name)
    result = []
    for c in chunks:
        result.extend(split_long(c))
    for i, c in enumerate(result):
        c["chunk_id"] = f"{doc_name}::{c['article']}::{i}"
    return result


def main() -> None:
    files = sorted(PAGES_DIR.glob("*.json"))
    if not files:
        print("Aucune page trouvée. Lance d'abord : python -m src.ingest")
        return
    all_chunks: list[dict] = []
    for f in files:
        pages = json.loads(f.read_text(encoding="utf-8"))
        chunks = build_chunks(pages, f.stem)
        print(f"{f.stem} : {len(chunks)} chunks")
        all_chunks.extend(chunks)
    CHUNKS_PATH.write_text(json.dumps(all_chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Total : {len(all_chunks)} chunks -> {CHUNKS_PATH.name}")


if __name__ == "__main__":
    main()
