# BuildCheck England

An Agno and Gemini assistant for England's planning and building regulations reference. Ask questions or upload building drawings for a source-cited design pre-check. The app reports which project details, consents and technical evidence still need verification.

## Run locally

1. Install dependencies with `pip install -r requirements.txt`.
2. Configure Gemini in `.env` using `.env.example`.
3. Start Ollama and ensure `nomic-embed-text` is installed.
4. Put `England_Building_Regulations_Reference.pdf` in `data/raw/`. The source PDF is ignored by Git.
5. Build the local index with `python -m src.knowledge`. The app can start as soon as the text index is ready. Vector indexing resumes when rerun. Use `python -m src.knowledge --text-only` to build just the offline index.
6. Start the app with `streamlit run app.py`.

A changed source PDF gets a separate index. England chat history uses its own SQLite file. The drawing pre-check uses the supplied England compilation and records the source document and physical PDF page. Confirm applicable editions, project consents and technical evidence with the relevant authority and project professionals.
