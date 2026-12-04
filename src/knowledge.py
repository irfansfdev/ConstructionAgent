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
    RAW_TEXT_PATH,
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
    # pre-flight: make sure the embedder works before inserting 800+ chunks
    try:
        test_vec = knowledge.vector_db.embedder.get_embedding("test")
        if not test_vec:
            raise RuntimeError("empty embedding")
        print("Embedder OK, dimensions:", len(test_vec))
    except Exception as e:
        print("EMBEDDER NOT WORKING, stopping:", str(e)[:200])
        print("If you use Ollama run: ollama pull nomic-embed-text")
        return

    from src.chunking import ClauseChunking
    knowledge.insert(
        path=RAW_TEXT_PATH,
        reader=TextReader(chunking_strategy=ClauseChunking()),
        metadata={"source": "KBTPR 2002 (web copy, updated 2014)"},
        skip_if_exists=True,
    )
    print("Done")
    print("Documents in collection:", knowledge.vector_db.get_count())


if __name__ == "__main__":
    build_knowledge()
