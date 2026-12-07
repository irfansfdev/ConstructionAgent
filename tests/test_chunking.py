import re
from pathlib import Path

from src.chunking import chunk_by_clause, norm, valid_clauses
from src.config import RAW_TEXT_PATH


def _chunks():
    text = Path(RAW_TEXT_PATH).read_text(encoding="utf-8")
    return chunk_by_clause(text)


def test_chunk_chapters_are_between_one_and_thirty():
    chunks = _chunks()
    clauses = {chunk["clause"] for chunk in chunks}

    assert all(1 <= int(re.split(r"[-.]", clause, maxsplit=1)[0]) <= 30 for clause in clauses)
    assert "61-299" not in clauses
    assert "60-119" not in clauses


def test_bulk_standards_table_remains_in_one_chunk():
    chunks = _chunks()
    bulk_chunk = next(chunk for chunk in chunks if norm(chunk["clause"]) == norm("25-2.1"))

    assert "1500" in bulk_chunk["text"]
    assert "40%" in bulk_chunk["text"]
    assert "Building Bulk Standards" in bulk_chunk["text"]


def test_valid_clauses_returns_normalized_chunk_clause_numbers():
    clauses = valid_clauses()

    assert "25-2.1" in clauses
    assert "60-119" not in clauses
    assert "61-299" not in clauses
