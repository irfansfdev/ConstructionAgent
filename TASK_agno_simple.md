# TASK for Copilot: simplify construction-agent to a pure Agno design

This file REPLACES all older TASK files (TASK_final_review.md, TASK_docling.md, TASK_drawing_only.md and the others). Ignore them.

Goal: very simple code that uses Agno's own building blocks (Agent, Knowledge, ChromaDb, OllamaEmbedder, RecursiveChunking,
TextReader, DoclingReader). No hard-coded rules, no guards, no custom helper modules. The Gemini model does the reading,
the comparison and the report. The code must be easy to read and to explain to someone else.

IMPORTANT
- All instructions are in THIS file. Ignore any other text pasted in the chat.
- Do not ask which task to do. Apply ALL steps A, B, C, D, E, F, G and H, in order.
- You may delete ONLY the files and folders listed in step A. Delete nothing else.
- Do not touch data/raw/, data/processed/kbtpr_clean.txt, scripts/clean_source.py, eval/questions.json, .env or the tmp/ folders.

---

## A) Delete these files and folders (only if they exist)

- src/rules.py, src/units.py, src/extract.py, src/review.py, src/regulation_check.py, src/report.py
- src/docparse.py, src/ocrcheck.py, src/clauses.py, src/chunking.py, src/evaluate.py, src/rescore.py, src/cli.py
- scripts/try_docling.py
- the whole tests/ folder
- eval/guard_log.jsonl

## B) requirements.txt (replace the whole file with exactly this)

```
agno
docling
ollama
chromadb
google-genai
python-dotenv
streamlit
```

Then run: `pip install -r requirements.txt`
(Docling is large: it installs PyTorch and OCR models. If the install fails, show me the exact error.)
Remove `reportlab` and `pytest` only from requirements.txt; do not uninstall anything.

## C) src/config.py (replace the whole file)

```python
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
```

## D) src/knowledge.py (replace the whole file)

```python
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
```

If the installed agno version uses different argument names for `Knowledge.insert`, `TextReader`, `RecursiveChunking`
or `ChromaDb`, fix only this file and tell me exactly what changed.

## E) src/agent.py (replace the whole file)

```python
"""The Agno agent: Gemini model + the regulations knowledge base + instructions."""
from agno.agent import Agent
from agno.models.google import Gemini

from src.config import GEMINI_MODEL
from src.knowledge import knowledge

INSTRUCTIONS = [
    "You are an assistant for the Karachi Building and Town Planning Regulations 2002 (KBTPR). The regulations are in your knowledge base; always search it before you answer.",
    "The user can (1) ask questions about the regulations, in English or Roman Urdu, or (2) upload a building drawing, site plan or PDF and ask whether it complies.",
    "Search the knowledge base with English queries. Search more than once with different wording when needed.",
    "Answer only from the retrieved regulation text. If the answer is not there, say: 'Not found in the provided documents.'",
    "Cite the clause number for every rule you use, and say which table row (plot size range) you used.",
    "When you review a drawing: first list what is written on it (plot size, covered area, setbacks or open spaces, height, storeys and other dimensions) and where you saw each value. Use only values that are written on the drawing; never measure, estimate or guess. If something is not written, say it is missing.",
    "Then compare every value with the matching rule from the regulations and write a report with these sections: 1. Overall result, 2. Values read from the drawing, 3. Compliant items, 4. Violations (drawing value vs required value, with the clause), 5. Could not be checked (missing values or no rule found), 6. Notes.",
    "If the building type (residential house, flats, commercial) is not clear, say so and state which type you assumed.",
    "Reply in the same language as the user's question. This is a pre-check, not a replacement for a licensed engineer or the authority's approval.",
]

agent = Agent(
    name="KBTPR Compliance Reviewer",
    model=Gemini(id=GEMINI_MODEL),
    knowledge=knowledge,
    search_knowledge=True,
    instructions=INSTRUCTIONS,
    markdown=True,
)

if __name__ == "__main__":
    while True:
        question = input("Ask your question (write exit to close): ").strip()
        if question.lower() == "exit":
            break
        if question:
            agent.print_response(question, markdown=True)
```

## F) app.py (replace the whole file)

```python
import os
import tempfile

import streamlit as st
from agno.knowledge.reader.docling_reader import DoclingReader
from agno.media import File, Image

from src.agent import agent

st.set_page_config(page_title="Karachi Construction Regulations Assistant", layout="wide")
st.title("Karachi Construction Regulations Assistant (KBTPR 2002)")
st.caption("Ask a question, or upload a drawing / PDF and ask whether it complies with the regulations.")

with st.sidebar:
    st.header("About")
    st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
    st.warning("This is a pre-check, not a replacement for a licensed engineer or the authority's approval. "
               "The regulation text does not include recent amendments and some parts are incomplete. "
               "AI answers can be wrong: verify important numbers.")

upload = st.file_uploader("Drawing or PDF (optional)", type=["png", "jpg", "jpeg", "webp", "pdf"])
use_docling = st.checkbox("Parse the uploaded file with Docling (layout + OCR) as extra text for the agent", value=True)
question = st.text_area(
    "Your question or instruction",
    value="Review this drawing against the regulations. Tell me what is correct and what is wrong.",
    height=100,
)

if st.button("Run", type="primary"):
    media, extra_text, path = {}, "", None
    try:
        if upload is not None:
            suffix = os.path.splitext(upload.name)[1].lower()
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(upload.getvalue())
                path = tmp.name
            if suffix == ".pdf":
                media["files"] = [File(filepath=path)]
            else:
                media["images"] = [Image(filepath=path)]
            if use_docling:
                with st.spinner("Docling is parsing the file (the first run downloads models and can take a few minutes)..."):
                    # If DoclingReader.read has a different signature in the installed agno version,
                    # adapt this call (it must return a list of documents with a .content text).
                    documents = DoclingReader(output_format="markdown").read(path)
                    extra_text = "\n\n".join(d.content for d in documents)[:15000]
        prompt = question
        if extra_text:
            prompt += ("\n\nText extracted from the uploaded file by Docling (it can contain errors; "
                       "the original file is attached):\n" + extra_text)
        with st.spinner("The agent is working..."):
            response = agent.run(prompt, **media)
        st.session_state["answer"] = response.content
    finally:
        if path and os.path.exists(path):
            os.remove(path)

if upload is not None and not upload.name.lower().endswith(".pdf"):
    st.image(upload, caption=upload.name)

answer = st.session_state.get("answer")
if answer:
    st.markdown(answer)
    st.download_button("Download the answer (.md)", answer, file_name="report.md")
elif answer is not None:
    st.error("No answer came back (Gemini may be busy). Please try again.")
```

## G) data/processed/kbtpr_tables.txt (new file; a clean copy of the residential bulk standards table)

Create this file with exactly this content (UTF-8):

```
KBTPR 2002, Clause 25-2.1. Building Bulk Standards (residential houses/bungalows), clean table copy.
All residential houses/bungalows shall observe the following standards, except where any of these standards are in conflict with Clause 25-9, in which case Clause 25-9 shall prevail.
COS means Compulsory Open Space. FAR 1:N means total covered area up to N times the plot area (FAR is the total floor area of a building divided by the area of the plot, clause 2.56).

| Plot size (sq yards) | Foot print | FAR | Minimum COS front | Minimum COS sides | Minimum COS rear |
|---|---|---|---|---|---|
| Up to 59 (49.5 m2) | 85% | 1:2 | None | None | 15 sq.ft. (4.5 sq.m) with min width 3 ft (0.9m) (the source text gives two values that do not match each other) |
| 60-119 (50.4-100 m2) | 85% | 1:2 | 3 ft (0.9m) | None | Courtyard 5 ft (1.5m) x 5 ft (1.5m) |
| 120 to 199 (100.8-167 m2) | 75% | 1:2 | 3 ft (0.9m) | None | 3 ft (0.9m) |
| 200-299 (168-251.3 m2) | 65% | 1:2 | 5 ft (1.5m) | 5 ft (1.5m) on one side | 7 ft (2.13m) |
| 300-399 (252-335.2 m2) | 65% | 1:1.8 | 5 ft (1.5m) | 5 ft (1.5m) on one side | 7 ft (2.13m) |
| 400-499 (336-419.3 m2) | 55% | 1:1.5 | 7.5 ft (2.25m) | 5 ft (1.5m) | 7 ft (2.13m) |
| 500-999 (420-839.5 m2) | 50% | 1:1 | 10 ft (3m) | 7 ft (2.1m) | 7.5 (2.25m) (the source text does not write the unit) |
| 1000-1499 (840.3-1259.6 m2) | 45% | 1:1 | 15 ft (4.56m) | 7 ft (2.1m) | 10 ft (3m) |
| 1500 (1260.5 m2) and larger | 40% | 1:1 | 15 ft (4.56m) | 7 ft (2.1m) | 10 ft (3m) |

Note. Plots where original allotment conditions or previous rules provide for higher FAR than the one provided in the above chart (25-2.1), the FAR which is on the higher side shall be adopted, and the number of floors shall be allowed in accordance with the allowable quantum of FAR.

KBTPR 2002, Clause 25-2.2.2. Height of all houses/bungalows is measured from plinth level, excluding parapet, overhead tank, lift machine room if required, staircase tower and barsati. It shall not exceed 35 ft (10.66 m) or three stories, whichever is less (except category H plots of 4000 sq yards and above, where 72 ft or 6 stories, whichever is less, will prevail).

KBTPR 2002, Clause 25-2.2.3. Plots abutting a public street on the rear shall be exempted from the provision of rear COS up to plot size of 59 sq yards (49.57 sq m). For plots greater than 59 sq yards (49.57 sq m), the rear COS shall be 50%.

KBTPR 2002, Clause 25-1.10.2. The height of the building shall not be above the podium level of 91 ft (27.72 m) MSL within 3/4 mile (1.2 km) radius of Quaid-e-Azam's Mausoleum.
```

## H) Finish

Do NOT rebuild the knowledge base yourself. Show me the final folder tree (src/, data/, scripts/, eval/) and print these commands:

```
ollama list
python -m src.knowledge
python -m src.agent
streamlit run app.py
```
