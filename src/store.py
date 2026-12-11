"""Étape 6 : stockage des clauses dans DuckDB + export Parquet.

Entrée  : data/processed/clauses.json
Sortie  : data/processed/clauses.duckdb, clauses.parquet
Usage   : python -m src.store
"""
import json

import duckdb
import pandas as pd

from src.config import CLAUSES_PATH, DB_PATH, PARQUET_PATH


def load_clauses() -> pd.DataFrame:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute("SELECT * FROM clauses").df()
    finally:
        con.close()


def build_db() -> int:
    """(Re)construit la base à partir de clauses.json. Retourne le nombre de clauses."""
    data = json.loads(CLAUSES_PATH.read_text(encoding="utf-8")) if CLAUSES_PATH.exists() else []
    if not data:
        DB_PATH.unlink(missing_ok=True)
        PARQUET_PATH.unlink(missing_ok=True)
        return 0
    df = pd.DataFrame(data)
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("CREATE OR REPLACE TABLE clauses AS SELECT * FROM df")
        con.execute(f"COPY clauses TO '{PARQUET_PATH.as_posix()}' (FORMAT PARQUET)")
    finally:
        con.close()
    return len(df)


def main() -> None:
    if not CLAUSES_PATH.exists():
        print("clauses.json introuvable. Lance d'abord : python -m src.extraction")
        return
    n = build_db()
    if n == 0:
        print("Aucune clause à stocker.")
        return
    print(f"{n} clauses stockées dans {DB_PATH.name} et {PARQUET_PATH.name}\n")
    print(load_clauses().groupby(["doc", "type_clause"]).size().rename("n"))


if __name__ == "__main__":
    main()
