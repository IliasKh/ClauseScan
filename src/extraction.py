"""Étape 5 : extraction structurée des clauses avec un LLM + validation Pydantic.

Entrée  : data/processed/chunks.json
Sortie  : data/processed/clauses.json (+ extraction_failures.log)
Usage   : python -m src.extraction --limit 5     (test rapide)
          python -m src.extraction               (tout)
"""
import argparse
import json
import re
import time
from typing import get_args

from pydantic import ValidationError

from src.config import CHUNKS_PATH, CLAUSES_PATH, FAILURES_PATH
from src.llm import call_llm
from src.schema import Clause, TypeClause

ALLOWED_TYPES = set(get_args(TypeClause))

PROMPT = """Tu es un assistant d'analyse de contrats d'assurance.
À partir du texte ci-dessous, extrais toutes les clauses utiles sous forme de LISTE JSON.
Chaque élément a exactement ces champs :
- "type_clause" : une valeur parmi {types}
- "garantie" : la garantie concernée (ex. "vol", "incendie") ou null
- "description" : résumé fidèle de la clause en une phrase
- "montant" : plafond, franchise ou montant cité dans le texte, ou null
- "condition" : condition d'application ou délai, ou null

Règles :
- N'invente rien : si une information n'est pas dans le texte, mets null.
- Si le texte ne contient aucune clause exploitable, réponds [].
- Réponds uniquement avec le JSON, sans texte autour.

TEXTE ({article}, page {page}) :
\"\"\"
{text}
\"\"\"
"""


def parse_json_list(raw: str) -> list:
    """Extrait une liste JSON d'une réponse de LLM (gère les ```json ... ```)."""
    raw = re.sub(r"```(?:json)?", "", raw).strip()
    start, end = raw.find("["), raw.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise ValueError("Aucune liste JSON trouvée dans la réponse")
    data = json.loads(raw[start : end + 1])
    if not isinstance(data, list):
        raise ValueError("La réponse n'est pas une liste")
    return data


def extract_chunk(chunk: dict) -> tuple[list[Clause], list[str]]:
    prompt = PROMPT.format(
        types=", ".join(f'"{t}"' for t in sorted(ALLOWED_TYPES)),
        article=chunk["article"],
        page=chunk["page"],
        text=chunk["text"],
    )
    items, err = None, ""
    for _ in range(2):  # une relance si le JSON est invalide
        try:
            items = parse_json_list(call_llm(prompt))
            break
        except ValueError as e:
            err = str(e)
    if items is None:
        return [], [f"JSON invalide : {err}"]

    clauses, errors = [], []
    for it in items:
        try:
            t = str(it.get("type_clause", "autre")).lower().strip()
            it["type_clause"] = t if t in ALLOWED_TYPES else "autre"
            clauses.append(
                Clause(
                    **it,
                    article=chunk["article"],
                    page=chunk["page"],
                    doc=chunk["doc"],
                    chunk_id=chunk["chunk_id"],
                )
            )
        except (ValidationError, TypeError, AttributeError) as e:
            errors.append(f"Clause rejetée : {str(e)[:200]}")
    return clauses, errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Nombre max de chunks (test)")
    args = parser.parse_args()

    if not CHUNKS_PATH.exists():
        print("chunks.json introuvable. Lance d'abord : python -m src.chunking")
        return
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    if args.limit:
        chunks = chunks[: args.limit]

    all_clauses: list[Clause] = []
    log_lines: list[str] = []
    try:
        for i, chunk in enumerate(chunks, start=1):
            clauses, errors = extract_chunk(chunk)
            all_clauses.extend(clauses)
            for e in errors:
                log_lines.append(f"{chunk['chunk_id']} | {e}")
            print(f"[{i}/{len(chunks)}] {chunk['doc']} {chunk['article']} -> {len(clauses)} clauses, {len(errors)} erreurs")
            time.sleep(0.5)  # évite de saturer l'API
    finally:
        CLAUSES_PATH.write_text(
            json.dumps([c.model_dump() for c in all_clauses], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        FAILURES_PATH.write_text("\n".join(log_lines), encoding="utf-8")
        print(f"Total : {len(all_clauses)} clauses valides, {len(log_lines)} rejets -> {CLAUSES_PATH.name}")


if __name__ == "__main__":
    main()
