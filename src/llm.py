"""Appel au LLM (Groq). Tout passe par call_llm() : change ce fichier pour changer de modèle."""
import os
import time

from dotenv import load_dotenv
from groq import Groq

from src.config import LLM_MODEL

load_dotenv(encoding="utf-8-sig")
_client = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY manquante : crée un fichier .env (voir .env.example).")
        _client = Groq(api_key=key)
    return _client


def call_llm(prompt: str, temperature: float = 0.0, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            r = _get_client().chat.completions.create(
                model=LLM_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
            )
            return r.choices[0].message.content
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = 5 * (attempt + 1)
            print(f"  [LLM] erreur ({e}). Nouvelle tentative dans {wait}s ...")
            time.sleep(wait)
