[![pytest](https://github.com/Virat023/study-forge/actions/workflows/pytest.yml/badge.svg?branch=main)](https://github.com/Virat023/study-forge/actions/workflows/pytest.yml)

# StudyForge

Local-first AI study and exam revision assistant built with Python 3.12, uv, Ollama, Pydantic, PyMuPDF, Streamlit, and pytest.

## Features
- PDF, Markdown, and TXT ingestion with page and section metadata
- Source-grounded concept summaries, formula sheets, flashcards, and exam questions
- Practice answer evaluation with marks, missing points, and improved answers
- Topic mastery tracking (mastery.json) and weak-topic revision plans
- CLI (study-forge) and Streamlit dashboard (app.py)

## Quick Start
1. Start Ollama and pull a model (default: qwen3:1.7b).
2. Run uv sync --extra dev and uv run pytest -v.
3. Run uv run study-forge health or uv run streamlit run app.py.
