# BuildCheck England

An Agno and Gemini assistant for England's planning and building regulations reference. Ask questions or upload building drawings for a source-cited design pre-check. The app reports which project details, consents and technical evidence still need verification.

## Run locally

1. Install dependencies with `pip install -r requirements.txt`.
2. Configure Gemini in `.env` using `.env.example`.
3. Start Ollama and ensure `nomic-embed-text` is installed.
4. Put `England_Building_Regulations_Reference.pdf` in `data/raw/`. The source PDF is ignored by Git.
5. Run `python -m scripts.clean_england_source` to extract `data/processed/england_regulations.txt` with the original PDF page numbers and document titles.
6. Run `python -m scripts.index_england` once to index the clean text. The app is ready after the local text index finishes. Chroma embeddings build afterward and resume if you rerun the command. Use `--text-only` to skip embedding generation.
7. Start the app with `streamlit run app.py`.

Rerun extraction and indexing when the source PDF changes. Agno's `TextReader` and `RecursiveChunking` split the clean text within each page, using chunks of up to 1,500 characters with a 200-character overlap. The agent retrieves up to four passages per search and uses Agno's Chroma hybrid search when the vector index is ready. Citations include the source title and physical PDF page. Confirm applicable editions, project consents and technical evidence with the relevant authority and project professionals.
