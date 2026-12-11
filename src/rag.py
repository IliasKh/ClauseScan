"""Étapes 7-8 : recherche sémantique (FAISS) + réponse avec citations.

Usage : python -m src.rag "Le vol de téléphone est-il couvert ?"
"""
import json
import sys

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from src.config import CHUNKS_PATH, EMBED_MODEL, INDEX_PATH, MIN_SCORE, TOP_K
from src.llm import call_llm

NOT_FOUND = "Information non trouvée dans les documents."

ANSWER_PROMPT = """Tu es un assistant qui répond à des questions sur des contrats d'assurance.
Réponds à la question UNIQUEMENT à partir des extraits ci-dessous.
Cite pour chaque information le document, l'article et la page, sous la forme (doc, Article X, p. N).
Si la réponse n'est pas dans les extraits, réponds exactement : "{not_found}"

EXTRAITS :
{context}

QUESTION : {question}

RÉPONSE :"""


class Retriever:
    def __init__(self) -> None:
        self.chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
        self.model = SentenceTransformer(EMBED_MODEL)
        self.index = self._load_or_build()

    def _load_or_build(self):
        if INDEX_PATH.exists() and INDEX_PATH.stat().st_mtime >= CHUNKS_PATH.stat().st_mtime:
            return faiss.read_index(str(INDEX_PATH))
        texts = ["passage: " + c["text"] for c in self.chunks]
        emb = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
        index = faiss.IndexFlatIP(emb.shape[1])
        index.add(np.asarray(emb, dtype="float32"))
        faiss.write_index(index, str(INDEX_PATH))
        return index

    def retrieve(self, question: str, k: int = TOP_K) -> list[dict]:
        q = self.model.encode(["query: " + question], normalize_embeddings=True)
        scores, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        return [{**self.chunks[i], "score": float(s)} for i, s in zip(ids[0], scores[0]) if i != -1]


def answer(question: str, retriever: Retriever, k: int = TOP_K, min_score: float = MIN_SCORE) -> dict:
    hits = retriever.retrieve(question, k)
    if not hits or hits[0]["score"] < min_score:
        return {"answer": NOT_FOUND, "sources": hits, "llm_called": False}
    context = "\n\n".join(f"[{h['doc']} | {h['article']} | page {h['page']}]\n{h['text']}" for h in hits)
    prompt = ANSWER_PROMPT.format(context=context, question=question, not_found=NOT_FOUND)
    return {"answer": call_llm(prompt).strip(), "sources": hits, "llm_called": True}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage : python -m src.rag "ta question"')
        sys.exit(1)
    r = Retriever()
    res = answer(" ".join(sys.argv[1:]), r)
    print(res["answer"], "\n")
    for h in res["sources"]:
        print(f"- {h['doc']} | {h['article']} | p.{h['page']} | score={h['score']:.3f}")
