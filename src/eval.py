"""Étape 10 : évaluation sur un jeu de questions écrit à la main.

1) python -m src.eval           -> lance les questions, écrit data/processed/eval_results.csv
2) ouvre le CSV, remplis la colonne 'correcte' (oui/non) à la main
3) python -m src.eval --score   -> calcule le % de réponses correctes
"""
import argparse

import pandas as pd

from src.config import EVAL_RESULTS_PATH, QUESTIONS_PATH
from src.rag import NOT_FOUND, Retriever, answer


def run() -> None:
    df = pd.read_csv(QUESTIONS_PATH, encoding="utf-8-sig").fillna("")
    retriever = Retriever()
    rows = []
    for _, row in df.iterrows():
        res = answer(row["question"], retriever)
        expected = str(row["article_attendu"]).strip().lower()
        doc = str(row["doc"]).strip()
        answerable = str(row["repondable"]).strip().lower() != "non"
        hit = any(
            h["article"].lower() == expected and (not doc or h["doc"] == doc) for h in res["sources"]
        )
        rows.append(
            {
                "question": row["question"],
                "repondable": "oui" if answerable else "non",
                "article_attendu": row["article_attendu"],
                "articles_retrouves": " | ".join(f"{h['doc']}:{h['article']}" for h in res["sources"]),
                "source_retrouvee": hit if answerable else "",
                "dit_non_trouve": res["answer"].strip() == NOT_FOUND,
                "reponse_systeme": res["answer"],
                "reponse_attendue": row["reponse_attendue"],
                "correcte": "",
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(EVAL_RESULTS_PATH, index=False, encoding="utf-8-sig")

    ans = out[out["repondable"] == "oui"]
    unans = out[out["repondable"] == "non"]
    if len(ans):
        print(f"Source correcte retrouvée (top-k) : {ans['source_retrouvee'].mean():.0%} ({len(ans)} questions)")
    if len(unans):
        print(f"« Non trouvé » correct sur questions sans réponse : {unans['dit_non_trouve'].mean():.0%} ({len(unans)} questions)")
    print(f"Résultats -> {EVAL_RESULTS_PATH}\nRemplis la colonne 'correcte' (oui/non) puis lance : python -m src.eval --score")


def score() -> None:
    out = pd.read_csv(EVAL_RESULTS_PATH, encoding="utf-8-sig").fillna("")
    done = out[out["correcte"].astype(str).str.lower().isin(["oui", "non"])]
    if done.empty:
        print("La colonne 'correcte' est vide.")
        return
    pct = (done["correcte"].str.lower() == "oui").mean()
    print(f"Réponses correctes : {pct:.0%} ({len(done)} questions évaluées)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", action="store_true")
    args = ap.parse_args()
    score() if args.score else run()
