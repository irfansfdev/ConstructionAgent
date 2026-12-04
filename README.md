# construction-agent

An AI agent that answers questions about Karachi construction regulations (KBTPR 2002) with clause-level citations.

## Setup

1. Create and activate a virtual environment: `python -m venv .venv`
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your Gemini API key as `GEMINI_API_KEY`.
4. Place source PDFs or text files in `data/raw/`.
