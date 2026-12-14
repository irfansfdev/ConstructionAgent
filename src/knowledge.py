"""The knowledge base: regulation text -> chunks -> embeddings -> ChromaDB."""
from agno.knowledge.chunking.recursive import RecursiveChunking
from agno.knowledge.embedder.ollama import OllamaEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.knowledge.reader.text_reader import TextReader
from agno.vectordb.chroma import ChromaDb
from agno.vectordb.search import SearchType

from src.config import (
    CHROMA_COLLECTION,
    CHROMA_PATH,
    EMBED_DIMS,
    EMBED_MODEL,
    REGULATIONS_FILE,
    TABLES_FILE,
)

knowledge = Knowledge(
    vector_db=ChromaDb(
        collection=CHROMA_COLLECTION,
        path=CHROMA_PATH,
        persistent_client=True,
        search_type=SearchType.hybrid,
        embedder=OllamaEmbedder(id=EMBED_MODEL, dimensions=EMBED_DIMS),
    ),
)


def build_knowledge():
    knowledge.insert(
        path=REGULATIONS_FILE,
        reader=TextReader(chunking_strategy=RecursiveChunking(chunk_size=1500, overlap=200)),
        skip_if_exists=True,
    )
    knowledge.insert(
        path=TABLES_FILE,
        reader=TextReader(chunking_strategy=RecursiveChunking(chunk_size=3000, overlap=0)),
        skip_if_exists=True,
    )
    print("Knowledge base ready")


if __name__ == "__main__":
    build_knowledge()