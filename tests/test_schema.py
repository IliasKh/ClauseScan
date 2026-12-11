import pytest
from pydantic import ValidationError

from src.extraction import parse_json_list
from src.schema import Clause


def _base(**kw):
    d = dict(
        type_clause="exclusion",
        description="Dommages intentionnels exclus.",
        article="Article 2",
        page=1,
        doc="contrat_test",
        chunk_id="c1",
    )
    d.update(kw)
    return d


def test_valid_clause():
    c = Clause(**_base(montant="5 000 MAD"))
    assert c.garantie is None and c.montant == "5 000 MAD"


def test_invalid_type_rejected():
    with pytest.raises(ValidationError):
        Clause(**_base(type_clause="n_importe_quoi"))


def test_missing_description_rejected():
    d = _base()
    d.pop("description")
    with pytest.raises(ValidationError):
        Clause(**d)


def test_parse_json_with_code_fence():
    raw = 'Voici :\n```json\n[{"type_clause": "garantie", "description": "Vol couvert"}]\n```'
    assert parse_json_list(raw)[0]["type_clause"] == "garantie"
