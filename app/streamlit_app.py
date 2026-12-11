"""Interface Streamlit : ajouter des contrats, poser des questions, explorer les clauses.

Usage : streamlit run app/streamlit_app.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.config import CHUNKS_PATH, CLAUSES_PATH, DB_PATH, MIN_SCORE, RAW, TOP_K
from src.pipeline import delete_document, process_pdf, safe_name

st.set_page_config(page_title="ClauseScan", page_icon="📄", layout="wide")
st.title("📄 ClauseScan")
st.caption("Ajoute tes contrats d'assurance, puis interroge-les : chaque réponse cite l'article et la page.")


@st.cache_resource(show_spinner="Chargement du modèle d'embeddings et de l'index ...")
def get_retriever():
    from src.rag import Retriever

    return Retriever()


@st.cache_data
def get_clauses():
    from src.store import load_clauses

    return load_clauses()


def load_json(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def refresh_caches() -> None:
    get_retriever.clear()
    get_clauses.clear()


tab_add, tab_qa, tab_table = st.tabs(["📥 Ajouter un contrat", "💬 Poser une question", "📊 Tableau des clauses"])

# ------------------------------------------------------------------ Ajouter
with tab_add:
    files = st.file_uploader("Choisis un ou plusieurs contrats (PDF)", type="pdf", accept_multiple_files=True)
    extract = st.checkbox(
        "Extraire aussi les clauses avec le LLM (plus long, remplit l'onglet « Tableau des clauses »)",
        value=True,
        help="Décoché : mode rapide. Les questions-réponses fonctionnent quand même.",
    )
    if st.button("Traiter les PDF", type="primary", disabled=not files):
        RAW.mkdir(parents=True, exist_ok=True)
        for f in files:
            name = safe_name(f.name)
            dest = RAW / f"{name}.pdf"
            dest.write_bytes(f.getbuffer())
            bar = st.progress(0.0, text=f"{name} : démarrage ...")

            def cb(stage: str, frac: float, _bar=bar, _name=name) -> None:
                _bar.progress(min(frac, 1.0), text=f"{_name} : {stage}")

            try:
                rep = process_pdf(dest, extract_clauses=extract, progress=cb)
                msg = f"{name} : {rep['pages']} pages ({rep['pages_ocr']} via OCR), {rep['chunks']} articles/chunks"
                if extract:
                    msg += f", {rep['clauses']} clauses extraites"
                    if rep["erreurs"]:
                        msg += f" ({rep['erreurs']} rejets, voir extraction_failures.log)"
                st.success(msg)
            except Exception as e:
                st.error(f"{name} : échec du traitement ({e})")
        refresh_caches()

    st.subheader("Documents chargés")
    chunks = load_json(CHUNKS_PATH)
    clauses = load_json(CLAUSES_PATH)
    if chunks:
        df_docs = pd.DataFrame(
            [
                {
                    "document": d,
                    "chunks": sum(c["doc"] == d for c in chunks),
                    "clauses": sum(c["doc"] == d for c in clauses),
                }
                for d in sorted({c["doc"] for c in chunks})
            ]
        )
        st.dataframe(df_docs, use_container_width=True, hide_index=True)
        to_delete = st.selectbox("Supprimer un document", [""] + list(df_docs["document"]))
        if to_delete and st.button(f"Supprimer « {to_delete} »"):
            delete_document(to_delete)
            refresh_caches()
            st.rerun()
    else:
        st.info("Aucun document pour le moment.")

# ------------------------------------------------------------------ Questions
with tab_qa:
    if not load_json(CHUNKS_PATH):
        st.warning("Aucun document chargé. Va dans l'onglet « Ajouter un contrat ».")
    else:
        question = st.text_input("Ta question", placeholder="Le vol de téléphone est-il couvert ?")
        k = st.slider("Nombre d'extraits utilisés", 1, 8, TOP_K)
        if st.button("Répondre") and question.strip():
            from src.rag import answer

            with st.spinner("Recherche et rédaction ..."):
                res = answer(question, get_retriever(), k=k, min_score=MIN_SCORE)
            st.subheader("Réponse")
            st.write(res["answer"])
            st.subheader("Sources")
            for h in res["sources"]:
                with st.expander(f"{h['doc']} — {h['article']} — page {h['page']} (score {h['score']:.2f})"):
                    st.text(h["text"])

# ------------------------------------------------------------------ Tableau
with tab_table:
    if not DB_PATH.exists():
        st.warning("Aucune clause extraite. Ajoute un contrat avec l'option « Extraire aussi les clauses » cochée.")
    else:
        df = get_clauses()
        c1, c2, c3 = st.columns(3)
        docs = c1.multiselect("Contrat", sorted(df["doc"].unique()))
        types = c2.multiselect("Type de clause", sorted(df["type_clause"].unique()))
        text = c3.text_input("Recherche texte")
        if docs:
            df = df[df["doc"].isin(docs)]
        if types:
            df = df[df["type_clause"].isin(types)]
        if text:
            mask = df.astype(str).apply(lambda col: col.str.contains(text, case=False, na=False)).any(axis=1)
            df = df[mask]
        st.dataframe(df, use_container_width=True)
        st.download_button("Télécharger en CSV", df.to_csv(index=False).encode("utf-8-sig"), "clauses.csv")
