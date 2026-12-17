"""Build the page-cited England text and vector indexes once per source snapshot."""
import os
import re
import sqlite3
from argparse import ArgumentParser
from contextlib import closing
from io import StringIO
from itertools import islice

from agno.knowledge.chunking.recursive import RecursiveChunking
from agno.knowledge.reader.text_reader import TextReader

from src.config import EMBED_DIMS, EMBED_MODEL
from src.knowledge import COLLECTION, INDEX_READY, SOURCE, TEXT_INDEX, vector_knowledge

PAGE_HEADER = re.compile(r"(?m)^--- Reference PDF p\. (\d+) \| (.+) ---\n")


def source_pages():
    if not SOURCE.is_file():
        raise FileNotFoundError("Generate the England text first with python -m scripts.clean_england_source.")
    _, *records = PAGE_HEADER.split(SOURCE.read_text(encoding="utf-8"))
    for page, title, text in zip(records[::3], records[1::3], records[2::3]):
        yield int(page), title, text


def pending_passages(existing):
    reader = TextReader(chunking_strategy=RecursiveChunking(chunk_size=1500, overlap=200))
    for page, title, text in source_pages():
        if not text.strip():
            continue
        citation = f"{title} | Reference PDF p. {page}"
        documents = reader.read(StringIO(text.strip()), name=citation)
        if not documents:
            raise RuntimeError(f"Agno could not read England reference page {page}.")
        for number, document in enumerate(documents, start=1):
            key = f"p{page:05d}-{number}"
            if key not in existing and document.content.strip():
                yield key, document.content.strip(), {"name": citation, "pdf_page": page}


def build_text_index():
    if TEXT_INDEX.is_file():
        return
    TEXT_INDEX.parent.mkdir(parents=True, exist_ok=True)
    temporary = TEXT_INDEX.with_suffix(f".{os.getpid()}.tmp")
    with closing(sqlite3.connect(temporary)) as db, db:
        db.execute("CREATE VIRTUAL TABLE passages USING fts5(name, page UNINDEXED, content)")
        db.executemany(
            "INSERT INTO passages VALUES (?, ?, ?)",
            ((meta["name"], meta["pdf_page"], text) for _, text, meta in pending_passages(set())),
        )
        if not db.execute("SELECT 1 FROM passages LIMIT 1").fetchone():
            raise RuntimeError("The reference contains no indexable text.")
    temporary.replace(TEXT_INDEX)
    print(f"England text index ready: {TEXT_INDEX}", flush=True)


def build_knowledge():
    """Resume the one-time index build and publish when complete."""
    from ollama import Client

    if not SOURCE.is_file():
        raise FileNotFoundError("Generate the England text first with python -m scripts.clean_england_source.")
    if INDEX_READY.is_file():
        print(f"England index already ready: {COLLECTION}")
        return

    vector_db = vector_knowledge().vector_db
    vector_db.create()
    collection = vector_db.client.get_collection(COLLECTION)
    existing = set(collection.get(include=[])["ids"])
    pending = pending_passages(existing)
    client = Client(timeout=90)
    indexed = len(existing)
    while batch := list(islice(pending, 8)):
        keys, texts, metadata = map(list, zip(*batch))
        embeddings = client.embed(model=EMBED_MODEL, input=texts, dimensions=EMBED_DIMS).embeddings
        if len(embeddings) != len(batch) or any(len(vector) != EMBED_DIMS for vector in embeddings):
            raise RuntimeError("Ollama returned unexpected embedding dimensions.")
        collection.upsert(ids=keys, documents=texts, embeddings=embeddings, metadatas=metadata)
        indexed += len(batch)
        print(f"Indexed {indexed} passages through PDF page {metadata[-1]['pdf_page']}", flush=True)

    if not indexed:
        raise RuntimeError("The reference contains no indexable text.")
    marker = INDEX_READY.with_suffix(f".{os.getpid()}.tmp")
    marker.write_text(str(collection.count()), encoding="utf-8")
    marker.replace(INDEX_READY)
    print(f"England index ready: {COLLECTION} ({collection.count()} passages)", flush=True)


def main():
    parser = ArgumentParser()
    parser.add_argument("--text-only", action="store_true", help="Build the local text index only.")
    args = parser.parse_args()
    build_text_index()
    if not args.text_only:
        build_knowledge()


if __name__ == "__main__":
    main()
