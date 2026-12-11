"""Schéma Pydantic des clauses extraites."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

TypeClause = Literal[
    "garantie",
    "exclusion",
    "franchise",
    "plafond",
    "obligation_assure",
    "delai",
    "autre",
]


class RawClause(BaseModel):
    """Ce que le LLM doit produire."""

    type_clause: TypeClause
    garantie: Optional[str] = None
    description: str = Field(min_length=5)
    montant: Optional[str] = None
    condition: Optional[str] = None


class Clause(RawClause):
    """Clause + métadonnées de traçabilité (d'où vient l'information)."""

    article: str
    page: int
    doc: str
    chunk_id: str
