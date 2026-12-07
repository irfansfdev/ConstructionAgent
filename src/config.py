import os

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("GOOGLE_API_KEY", os.getenv("GEMINI_API_KEY", ""))

GEMINI_MODEL = os.getenv("GEMINI_MODEL")
RAW_TEXT_PATH = "data/processed/kbtpr_clean.txt"
CHROMA_PATH = "tmp/chromadb_recursive"
CHROMA_COLLECTION = "kbtpr_recursive"
EMBED_MODEL = "nomic-embed-text"
EMBED_DIMS = 768
