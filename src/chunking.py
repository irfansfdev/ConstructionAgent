import re
from typing import List

from agno.knowledge.chunking.strategy import ChunkingStrategy
from agno.knowledge.document import Document

CLAUSE = re.compile(
    r"^\s*(\d{1,2}[-.]\d{1,3}(?:\.\d{1,3})*)\.?\s"
    r"(?!\s*(?:m\b|meters?|metres?|ft\b|feet|sq|mm|cm|inch|%))",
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
    matches = [m for m in CLAUSE.finditer(text) if not m.group(1).startswith("0")]
    raw = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.start():end].strip()
        if len(body) > 40:
            raw.append({"clause": m.group(1), "body": body[:3000]})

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


class ClauseChunking(ChunkingStrategy):
    """KBTPR ko clause number ke hisab se todta hai, parent heading ke context ke saath."""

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
