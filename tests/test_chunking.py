from src.chunking import build_chunks, split_long


def test_split_by_article():
    pages = [
        {
            "page": 1,
            "text": "Article 1 Objet\nLe présent contrat garantit les dommages au véhicule assuré.\n"
            "Article 2 Exclusions\nSont exclus les dommages causés intentionnellement par l'assuré.",
        }
    ]
    chunks = build_chunks(pages, "contrat_test")
    assert [c["article"] for c in chunks] == ["Article 1", "Article 2"]
    assert all(c["doc"] == "contrat_test" and c["page"] == 1 for c in chunks)
    assert chunks[0]["chunk_id"] != chunks[1]["chunk_id"]


def test_long_chunk_is_split():
    chunk = {"doc": "d", "article": "Article 1", "page": 1, "text": "\n".join(["x" * 100] * 40)}
    parts = split_long(chunk, max_chars=1000)
    assert len(parts) > 1
    assert all(len(p["text"]) <= 1000 for p in parts)
