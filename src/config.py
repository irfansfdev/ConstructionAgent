import os

from dotenv import load_dotenv

load_dotenv()

GEMINI_MODEL = os.getenv("GEMINI_MODEL")

EMBED_MODEL = "nomic-embed-text"
EMBED_DIMS = 768

# Vector database (ChromaDB), stored on disk
CHROMA_PATH = "tmp/chromadb_kbtpr"
CHROMA_COLLECTION = "kbtpr"

# The regulation documents that go into the knowledge base
REGULATIONS_FILE = "data/processed/kbtpr_clean.txt"
TABLES_FILE = "data/processed/kbtpr_tables.txt"