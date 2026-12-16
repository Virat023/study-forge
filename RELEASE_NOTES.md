Set-Location C:\Users\91767\study-forge; [System.IO.File]::WriteAllText("$PWD\RELEASE_NOTES.md", ((Get-Clipboard -Raw) -replace "`r?`n", "`n").TrimEnd() + "`n", [System.Text.UTF8Encoding]::new($false)); git add RELEASE_NOTES.md; git commit -m "Add RELEASE_NOTES.md for v1.0.0"; git push origin main
---

# StudyForge v1.1.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama (`qwen3:1.7b`), Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.1.0

- **Multi-File Loading & Source Attribution:** Load and merge multiple PDF, Markdown, or TXT files via `load_documents()` with per-chunk source and page/section attribution (`--extra-files` in the CLI and multi-file upload in `app.py`).
- **PDF Page-Range Scoping:** Filter 1-based page selections (such as `1-4, 7, 10-12`) with bounds checking in `parse_page_range()` and `--pages`.
- **Syllabus Topic Filtering:** Narrow extracted chunks by syllabus keywords or headings via `scope_document_topics()` and `--syllabus`.
- **Streamlit UI & UX Improvements:**
  - Updated title (`StudyForge | Local-First Exam Revision Assistant`), visual hierarchy, and dark/light typography contrast.
  - Added inline and sidebar upload controls with active source/scope status and a scoped chunk preview expander.
  - Grouped **Generation Settings** (`Flashcards`, `Short Questions`, `Long Questions`) and added a 5-stage generation progress bar.
  - Separated practice answer evaluation fields, added an explicit estimate disclaimer plus **View Model Answer** and **Practice Again** controls, and structured the **Mastery & Revision Plan** view around practice history.
- **Test Coverage:** Expanded `pytest` suite (`22` passing tests) covering page ranges, bounds errors, syllabus filtering, and multi-document merging.
