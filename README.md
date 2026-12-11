# 📄 ClauseScan

> OCR + LLM + RAG pipeline that reads insurance contracts (PDFs, including scans), extracts clauses into a structured table, and answers questions **with article and page citations**.

---

## The problem

An insurance contract is dozens of pages of legal text. Answering "is a phone stolen from my car covered?" means finding the right article, then spotting exceptions in another one. A bare LLM may invent an answer, gives no proof, and cannot read scanned pages.

**ClauseScan** tackles this in two ways:

1. **Structured extraction**: turn each contract into a table of clauses (coverages, exclusions, deductibles, limits, deadlines), keeping the source article and page.
2. **Sourced Q&A**: answer in natural language using only the retrieved passages, cite the source, and say "Information not found" when the contract does not contain the answer.

## Architecture

See the diagram in the French section above.

| Step | Purpose | File | Technologies |
|---|---|---|---|
| 1. Ingestion / OCR | Native text when available, otherwise page-level OCR | `src/ingest.py` | PyMuPDF, Tesseract (French) |
| 2. Chunking | One chunk per article, with document, article, page | `src/chunking.py` | regex, per-page fallback |
| 3. Schema | Standard clause format with validation | `src/schema.py` | Pydantic |
| 4. Extraction | LLM fills JSON records; rejects are logged | `src/extraction.py`, `src/llm.py` | Groq (Llama 3.3 70B) |
| 5. Storage | Queryable clause table | `src/store.py` | DuckDB, Parquet |
| 6. Retrieval | Semantic index of chunks | `src/rag.py` | multilingual-e5-small, FAISS |
| 7. Answering | Answers limited to retrieved passages, with citations | `src/rag.py` | `MIN_SCORE` threshold + strict prompt |
| 8. UI | PDF upload, Q&A, clause table | `app/streamlit_app.py` | Streamlit |


## Design choices

- **Traceability**: every clause and answer keeps its document, article and page, so anything can be checked at the source.
- **Abstention**: two guardrails against made-up answers: a similarity threshold (below it, the LLM is not even called) and a prompt that forces "Information not found" when the context lacks the answer.
- **Validated outputs**: the LLM outputs JSON validated by Pydantic; invalid clauses are rejected and logged in `data/processed/extraction_failures.log`.
- **Incremental pipeline**: adding a contract from the UI reruns every step for that document only, with no duplicates when reprocessing it.

## Installation (Windows, PowerShell)

Requirements: Python 3.10+ and [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) with the **French language pack** selected during installation.

```powershell
git clone https://github.com/IliasKh/clausescan.git
cd clausescan
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Then open `.env` and set your [Groq](https://console.groq.com/) API key:

```
GROQ_API_KEY=your_key_here
```

If Tesseract is not in `C:\Program Files\Tesseract-OCR\`, adjust `TESSERACT_CMD` in `src/config.py`. On Linux/macOS, see the collapsible section in the French part.

## Usage

### Option 1: from the app (recommended)

```powershell
streamlit run app\streamlit_app.py
```

1. **📥 Add a contract** tab: pick one or more PDFs and click *Traiter les PDF* (fast mode: untick clause extraction to get Q&A only).
2. **💬 Ask a question** tab: ask, read the answer, expand the sources.
3. **📊 Clause table** tab: filter by contract or clause type, export to CSV.

### Option 2: command line

```powershell
python -m src.pipeline data\raw\my_contract.pdf       # everything in one command
```

or step by step (all PDFs in `data\raw\`):

```powershell
python -m src.ingest
python -m src.chunking
python -m src.extraction --limit 5     # quick test on 5 chunks
python -m src.extraction
python -m src.store
python -m src.rag "Is phone theft covered?"
```

## Project structure

```
clausescan/
├── app/streamlit_app.py     # interface
├── src/
│   ├── config.py            # chemins, modèles, seuils
│   ├── ingest.py            # lecture PDF + OCR
│   ├── chunking.py          # découpage par article
│   ├── schema.py            # schéma Pydantic des clauses
│   ├── llm.py               # appel au LLM (Groq)
│   ├── extraction.py        # extraction structurée
│   ├── store.py             # DuckDB / Parquet
│   ├── rag.py               # embeddings, FAISS, réponse avec citations
│   ├── pipeline.py          # pipeline complet pour un PDF
├── tests/                   # tests unitaires (pytest)
├── data/
│   ├── raw/                 # PDF (non versionnés)
│   ├── processed/           # sorties intermédiaires
├── requirements.txt
└── .env.example
```

Tests : `python -m pytest tests`


## Limitations and next steps

- **OCR** quality depends on the scan; a misread figure can go unnoticed.
- **Complex tables** are flattened to text; ideas: pdfplumber or a layout-detection model.
- **Chunking** relies on "Article N" numbering; adapt `ARTICLE_RE` in `src/chunking.py` for other formats.
- **LLM errors**: extraction can miss or missummarize a clause, hence traceability and evaluation.
- **Versioning**: no handling of amendments or successive contract versions.
- **Privacy**: excerpts are sent to an external API; in a real setting, use a local LLM (e.g. via Ollama).
- **Ideas**: passage reranking, hybrid (keyword + semantic) search, extension to other regulatory documents (OPCI/FPCT funds…), automatic contract comparison.

## Licence

MIT, voir [LICENSE](LICENSE).

## Author

- **Ilias Khalifi** — engineering student at ENIAD Berkane (Artificial Intelligence & Digital).
- **LinkedIn:** https://www.linkedin.com/in/ilias-khalifi-b274a4269/
- **Email:** khalias2004@gmail.com