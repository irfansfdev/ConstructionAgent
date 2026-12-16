import os

from dotenv import load_dotenv

load_dotenv()

GEMINI_MODEL = os.getenv("GEMINI_MODEL")

EMBED_MODEL = "nomic-embed-text"
EMBED_DIMS = 768

APP_NAME = "BuildCheck England"
REGULATIONS_FILE = "data/raw/England_Building_Regulations_Reference.pdf"
CHROMA_PATH = "tmp/chromadb_england"
