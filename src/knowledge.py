"""Search the supplied England reference by source title and physical PDF page."""
import hashlib
import json
import os
import re
import sqlite3
from bisect import bisect_right
from itertools import islice
from functools import lru_cache
from pathlib import Path

from pypdfium2 import PdfDocument

from src.config import CHROMA_PATH, EMBED_DIMS, EMBED_MODEL, REGULATIONS_FILE

SOURCE = Path(REGULATIONS_FILE)
if SOURCE.is_file():
    with SOURCE.open("rb") as stream:
        source_hash = hashlib.file_digest(stream, "sha256").hexdigest()[:16]
else:
    source_hash = "missing"
COLLECTION = f"england_v1_{source_hash}"
MANIFEST = Path(CHROMA_PATH) / f"{COLLECTION}.json"
TEXT_INDEX = Path(CHROMA_PATH) / f"{COLLECTION}.sqlite3"
@lru_cache(maxsize=1)
def vector_knowledge():
    from agno.knowledge.embedder.ollama import OllamaEmbedder
    from agno.knowledge.knowledge import Knowledge
    from agno.vectordb.chroma import ChromaDb
    from agno.vectordb.search import SearchType

    embedder = OllamaEmbedder(id=EMBED_MODEL, dimensions=EMBED_DIMS, timeout=15)
    vector_db = ChromaDb(
        collection=COLLECTION, path=CHROMA_PATH, persistent_client=True,
        search_type=SearchType.hybrid, embedder=embedder,
    )
    return Knowledge(vector_db=vector_db)


def index_ready():
    return SOURCE.is_file() and (TEXT_INDEX.is_file() or MANIFEST.is_file())


def page_chunks(text, size=4100, overlap=260):
    while len(text) > size:
        end = max(text.rfind("\n", size - 600, size), text.rfind(" ", size - 400, size))
        end = end if end > 0 else size
        yield text[:end].strip()
        text = text[end - overlap:]
    if text.strip():
        yield text.strip()


def source_pages():
    with PdfDocument(SOURCE) as pdf:
        titles = {}
        for bookmark in pdf.get_toc():
            page = bookmark.get_dest()
            if page is not None and bookmark.level < 2:
                titles[page.get_index()] = bookmark.get_title().strip()
        starts = sorted(titles)
        for index in range(len(pdf)):
            pos = bisect_right(starts, index)
            title = titles[starts[pos - 1]] if pos else "England Building Regulations Reference"
            page = pdf[index]
            try:
                textpage = page.get_textpage()
                try:
                    text = textpage.get_text_bounded()
                finally:
                    textpage.close()
            finally:
                page.close()
            text = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n").replace("\x00", ""))
            yield index + 1, title, text


def build_text_index():
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Place the England reference at {SOURCE}.")
    if TEXT_INDEX.is_file():
        return
    TEXT_INDEX.parent.mkdir(parents=True, exist_ok=True)
    temporary = TEXT_INDEX.with_suffix(f".{os.getpid()}.indexing")
    db = sqlite3.connect(temporary)
    page_count = count = 0
    try:
        db.execute("DROP TABLE IF EXISTS passages")
        db.execute("CREATE VIRTUAL TABLE passages USING fts5(title, page UNINDEXED, content)")
        for page_count, title, text in source_pages():
            chunks = [(title, page_count, chunk) for chunk in page_chunks(text)]
            db.executemany("INSERT INTO passages VALUES (?, ?, ?)", chunks)
            count += len(chunks)
            if page_count % 500 == 0:
                print(f"Text index: processed {page_count} PDF pages", flush=True)
        if not count:
            raise RuntimeError("The reference contains no searchable text.")
        db.commit()
    finally:
        db.close()
    try:
        temporary.replace(TEXT_INDEX)
    except PermissionError:
        if not TEXT_INDEX.is_file():
            raise
        temporary.unlink()
    print(f"England text index ready: {page_count} pages, {count} passages.", flush=True)


def retrieve_england(query, num_documents=None, **kwargs):
    """Agno search tool uses the vector index when ready and local text search otherwise."""
    limit = num_documents or 8
    if MANIFEST.is_file():
        try:
            documents = vector_knowledge().search(query, max_results=limit)
            if documents:
                return [document.to_dict() for document in documents]
        except Exception as exc:
            print(f"England vector search unavailable; using the text index ({type(exc).__name__}).")
    if not TEXT_INDEX.is_file():
        return []
    ignored = set("what which when where that this does with from about need should must have before after england building regulations please".split())
    words = list(dict.fromkeys(word for word in re.findall(r"[a-z0-9]+", query.lower())
                              if len(word) >= 3 and word not in ignored))
    if not words:
        words = re.findall(r"[a-z0-9]+", query.lower())
    if not words:
        return []
    named_parts = re.findall(r"\b((?:approved document|part)\s+[a-z])\b", query.lower())
    expression = " OR ".join(f'{chr(34)}{term}{chr(34)}' for term in [*named_parts, *words[:18]])
    db = sqlite3.connect(f"{TEXT_INDEX.resolve().as_uri()}?mode=ro", uri=True)
    try:
        hits = db.execute(
            "SELECT title, page, content FROM passages WHERE passages MATCH ? "
            "ORDER BY bm25(passages, 1.6, 0, 1) LIMIT ?", (expression, limit),
        ).fetchall()
    finally:
        db.close()
    return [
        {"name": title, "content": f"Source: {title} | Reference PDF p. {page}\n\n{content}",
         "meta_data": {"pdf_page": page}}
        for title, page, content in hits
    ]


def build_knowledge():
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Place the England reference at {SOURCE}.")
    if MANIFEST.is_file():
        print(f"England index already ready: {COLLECTION}")
        return
    vector_db = vector_knowledge().vector_db
    vector_db.create()
    collection = vector_db.client.get_collection(COLLECTION)
    existing = set(collection.get(include=[])["ids"])
    page_count = 0
    text_pages = 0

    def documents():
        nonlocal page_count, text_pages
        for page_count, title, text in source_pages():
            if text.strip():
                text_pages += 1
            for n, chunk in enumerate(page_chunks(text), start=1):
                key = f"p{page_count:05d}-{n}"
                if key not in existing:
                    name = f"{title} | Reference PDF p. {page_count}"
                    yield key, name, page_count, f"Source: {name}\n\n{chunk}"

    pending = documents()
    indexed = len(existing)
    from ollama import Client

    batch_client = Client(timeout=90)
    while batch := list(islice(pending, 8)):
        keys, titles, pages, texts = map(list, zip(*batch))
        embeddings = batch_client.embed(model=EMBED_MODEL, input=texts, dimensions=EMBED_DIMS).embeddings
        if len(embeddings) != len(batch) or any(len(item) != EMBED_DIMS for item in embeddings):
            raise RuntimeError("Ollama returned unexpected embedding dimensions.")
        collection.upsert(
            ids=keys, documents=texts, embeddings=embeddings,
            metadatas=[{"name": title, "pdf_page": page} for title, page in zip(titles, pages)],
        )
        indexed += len(batch)
        print(f"Indexed {indexed} passages through PDF page {pages[-1]}", flush=True)

    if not indexed or not text_pages:
        raise RuntimeError("The reference contains no indexable text.")
    manifest = {"pages": page_count, "text_pages": text_pages, "passages": indexed}
    temp = MANIFEST.with_suffix(".tmp")
    temp.write_text(json.dumps(manifest), encoding="utf-8")
    temp.replace(MANIFEST)
    print(f"England index ready: {manifest}", flush=True)


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("--text-only", action="store_true", help="Build the offline text index without Ollama embeddings.")
    args = parser.parse_args()
    build_text_index()
    if not args.text_only:
        build_knowledge()
