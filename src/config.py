"""Configuration centrale : chemins et modèles."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
EVAL_DIR = ROOT / "data" / "eval"

PAGES_DIR = PROC / "pages"
CHUNKS_PATH = PROC / "chunks.json"
CLAUSES_PATH = PROC / "clauses.json"
FAILURES_PATH = PROC / "extraction_failures.log"
DB_PATH = PROC / "clauses.duckdb"
PARQUET_PATH = PROC / "clauses.parquet"
INDEX_PATH = PROC / "index.faiss"

QUESTIONS_PATH = EVAL_DIR / "questions.csv"
EVAL_RESULTS_PATH = PROC / "eval_results.csv"

# Chemin de Tesseract sous Windows (adapte-le si besoin)
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

EMBED_MODEL = "intfloat/multilingual-e5-small"
LLM_MODEL = "openai/gpt-oss-120b"

TOP_K = 4
# Seuil de similarité en dessous duquel on répond "non trouvé" sans appeler le LLM.
# À calibrer avec ton jeu de questions (voir README).
MIN_SCORE = 0.75
