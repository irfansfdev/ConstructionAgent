"""Index the cleaned England reference and retrieve page-cited passages."""
import hashlib
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from src.config import CHROMA_PATH, EMBED_DIMS, EMBED_MODEL, REGULATIONS_FILE

SOURCE = Path(REGULATIONS_FILE)
if SOURCE.is_file():
    with SOURCE.open("rb") as stream:
        source_hash = hashlib.file_digest(stream, "sha256").hexdigest()[:16]
else:
    source_hash = "missing"
COLLECTION = f"england_agno_recursive_{source_hash}"
INDEX_READY = Path(CHROMA_PATH) / f"{COLLECTION}.ready"
TEXT_INDEX = INDEX_READY.with_suffix(".sqlite3")
MAX_RESULTS = 4
REFERENCE_LIST_HEADING = "LIST OF APPROVED DOCUMENTS"


@lru_cache(maxsize=1)
def vector_knowledge():
    from agno.knowledge.embedder.ollama import OllamaEmbedder
    from agno.knowledge.knowledge import Knowledge
    from agno.vectordb.chroma import ChromaDb
    from agno.vectordb.search import SearchType

    return Knowledge(
        vector_db=ChromaDb(
            collection=COLLECTION,
            path=CHROMA_PATH,
            persistent_client=True,
            search_type=SearchType.hybrid,
            embedder=OllamaEmbedder(id=EMBED_MODEL, dimensions=EMBED_DIMS, timeout=15),
        ),
        max_results=MAX_RESULTS,
    )


def index_ready():
    return SOURCE.is_file() and (TEXT_INDEX.is_file() or INDEX_READY.is_file())


def retrieve_england(query, num_documents=None, **kwargs):
    limit = min(num_documents or MAX_RESULTS, MAX_RESULTS)
    if INDEX_READY.is_file():
        try:
            documents = vector_knowledge().search(query, max_results=limit * 2)
            passages = [
                document.to_dict()
                for document in documents
                if not document.content.lstrip().startswith(REFERENCE_LIST_HEADING)
            ]
            if passages:
                return passages[:limit]
        except Exception as exc:
            print(f"England hybrid search unavailable ({type(exc).__name__}); using text search.")
    terms = list(dict.fromkeys(re.findall(r"[a-z0-9]+", query.lower())))[:16]
    if not terms or not TEXT_INDEX.is_file():
        return []
    expression = " OR ".join(f'"{term}"' for term in terms)
    with closing(sqlite3.connect(f"{TEXT_INDEX.resolve().as_uri()}?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT name, page, content FROM passages WHERE passages MATCH ? "
            "AND ltrim(content) NOT LIKE ? "
            "ORDER BY bm25(passages, 1.6, 0, 1) LIMIT ?",
            (expression, f"{REFERENCE_LIST_HEADING}%", limit),
        ).fetchall()
    return [{"name": name, "content": text, "meta_data": {"pdf_page": page}} for name, page, text in rows]

if __name__ == "__main__":
    from scripts.index_england import main

    main()
