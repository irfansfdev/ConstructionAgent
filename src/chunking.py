import re
from pathlib import Path
from typing import List

from agno.knowledge.chunking.strategy import ChunkingStrategy
from agno.knowledge.document import Document

from src.config import RAW_TEXT_PATH

CLAUSE = re.compile(
    r"^\s*(\d{1,2}[-.]\d{1,3}(?:\.\d{1,3})*)\.?\s"
    r"(?!\s*(?:m\b|meters?|metres?|ft\b|feet|sq|mm|cm|inch|%|"
    r"\(\s*\d+(?:\.\d+)?\s*(?:m\b|meters?|metres?|ft\b|feet)\b))",
    re.M,
)

def norm(c):
    return re.sub(r"^(\d+)\.(?=\d)", r"\1-", c)


def parents(c):
    out, c = [], norm(c)
    while "." in c:
        c = c.rsplit(".", 1)[0]
        out.append(c)
    return out


def chunk_by_clause(text):
    matches = [
        m for m in CLAUSE.finditer(text)
        if 1 <= int(re.split(r"[-.]", m.group(1), maxsplit=1)[0]) <= 30
    ]
    raw = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.start():end].strip()
        if len(body) > 40:
            raw.append({"clause": m.group(1), "body": body[:6000]})

    index = {}
    for c in raw:
        index.setdefault(norm(c["clause"]), c["body"])

    chunks = []
    for c in raw:
        ctx = []
        for p in reversed(parents(c["clause"])):
            if p in index:
                snippet = " ".join(index[p].split())[:250]
                ctx.append(f"[{p}] {snippet}")
        prefix = ("Context: " + " | ".join(ctx) + "\n") if ctx else ""
        chunks.append({"clause": c["clause"], "text": prefix + c["body"]})
    return chunks


def valid_clauses():
    text = Path(RAW_TEXT_PATH).read_text(encoding="utf-8")
    return {norm(chunk["clause"]) for chunk in chunk_by_clause(text)}


class ClauseChunking(ChunkingStrategy):

    def chunk(self, document: Document) -> List[Document]:
        result = []
        for c in chunk_by_clause(document.content):
            n = len(result) + 1
            content = f"[KBTPR clause {c['clause']}]\n{c['text']}"
            meta = document.meta_data.copy()
            meta["clause"] = c["clause"]
            meta["chunk"] = n
            meta["chunk_size"] = len(content)
            result.append(
                Document(
                    id=self._generate_chunk_id(document, n, content),
                    name=document.name,
                    meta_data=meta,
                    content=content,
                )
            )
        return result


if __name__ == "__main__":
    raw_text = Path(RAW_TEXT_PATH).read_text(encoding="utf-8")
    chunks = chunk_by_clause(raw_text)
    highest_chapter = max(
        (int(re.split(r"[-.]", chunk["clause"], maxsplit=1)[0]) for chunk in chunks),
        default=0,
    )
    bulk_chunk = next(
        (chunk for chunk in chunks if norm(chunk["clause"]) == norm("25-2.1")),
        None,
    )
    print("Chunks:", len(chunks))
    print("Highest chapter kept:", highest_chapter)
    print("Clause 25-2.1 chunk length:", len(bulk_chunk["text"]) if bulk_chunk else 0)
