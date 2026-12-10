"""The knowledge base: regulation text -> chunks -> embeddings -> ChromaDB. All parts are Agno building blocks."""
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
        search_type=SearchType.hybrid,  # vector search + keyword search
        embedder=OllamaEmbedder(id=EMBED_MODEL, dimensions=EMBED_DIMS),
    ),
)


def build_knowledge():
    # 1) the full regulation text, split by Agno's recursive chunking
    knowledge.insert(
        path=REGULATIONS_FILE,
        reader=TextReader(chunking_strategy=RecursiveChunking(chunk_size=1500, overlap=200)),
        skip_if_exists=True,
    )
    # 2) a clean copy of the bulk standards table (bigger chunk so the whole table stays together)
    knowledge.insert(
        path=TABLES_FILE,
        reader=TextReader(chunking_strategy=RecursiveChunking(chunk_size=3000, overlap=0)),
        skip_if_exists=True,
    )
    print("Knowledge base ready")


if __name__ == "__main__":
    build_knowledge()