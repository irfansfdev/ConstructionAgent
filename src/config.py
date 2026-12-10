import os

from dotenv import load_dotenv

load_dotenv()

# .env must contain: GOOGLE_API_KEY=...  and  GEMINI_MODEL=<name of a Gemini Flash model from Google AI Studio>
GEMINI_MODEL = os.getenv("GEMINI_MODEL")

# Local embedding model (Ollama): run `ollama pull nomic-embed-text` once
EMBED_MODEL = "nomic-embed-text"
EMBED_DIMS = 768

# Vector database (ChromaDB), stored on disk
CHROMA_PATH = "tmp/chromadb_kbtpr"
CHROMA_COLLECTION = "kbtpr"

# The regulation documents that go into the knowledge base
REGULATIONS_FILE = "data/processed/kbtpr_clean.txt"
TABLES_FILE = "data/processed/kbtpr_tables.txt"