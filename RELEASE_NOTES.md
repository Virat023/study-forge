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
---

# StudyForge v1.2.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama (`qwen3:1.7b`), Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.2.0

- **CSV & Anki Deck Flashcard Export:** Added `format_flashcards_csv()` and `format_flashcards_anki()` in `study_forge.generator.flashcards` with clean CSV escaping and tab-delimited Anki import formatting (`#separator:tab`, `#html:false`, and `Topic :: Source` tags).
- **CLI Export Format Option:** Added `--format {md,csv,anki}` to `study-forge generate --kind flashcards` for exporting flashcard decks directly to CSV or Anki-ready `.txt` files.
- **Streamlit Flashcard Downloads:** Added **Flashcards (.csv)** and **Anki Import (.txt)** download buttons alongside Markdown study pack exports when generating flashcards in `app.py`.
- **Expanded Automated Test Suite:** Added `tests/test_flashcards_export.py` and CLI integration tests (`28` passing `pytest` tests total).
---

# StudyForge v1.5.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.5.0

- **PyMuPDF Migration:** Replaced deprecated `fitz` imports with `pymupdf` in `src/study_forge/ingestion/document_loader.py`.
- **Session Tags & Filtering:** Added `tags` to `StudySession` and `filter_sessions()` in `src/study_forge/sessions.py`, with tag input and search/kind filtering in the Streamlit sidebar.
- **CLI Session Management & Exports:** Added the `sessions` subcommand (`--list`, `--show`, `--delete`, `--query`, `--kind`) and `--formula-sheet`, `--question-paper`, and `--answer-key` flags on `generate` in `src/study_forge/cli.py`.
- **Test Suite:** `38` passing `pytest` tests covering CLI session/export workflows, session persistence/filtering, evaluation, flashcards, ingestion, practice, and mastery tracking.
---

# StudyForge v1.6.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.6.0

- **Mastery Analytics:** Added `MasterySummary` and `summarize_mastery()` in `src/study_forge/tracker.py`, plus summary metrics and a topic score bar chart in the Streamlit UI.
- **Session Rename & Bundle Export:** Added `rename_session()` and `format_session_bundle_md()` in `src/study_forge/sessions.py` along with `--rename`, `--session-id`, `--tags`, and `--bundle` options on `study-forge sessions`.
- **PDF Study Exports:** Added `export_markdown_to_pdf()` using `pymupdf` in `src/study_forge/generator/pdf_export.py` and the `--pdf` option on `study-forge generate`.
- **Test Suite:** `43` passing `pytest` tests across CLI, session persistence/bundling, PDF exports, evaluation, flashcards, ingestion, practice, and mastery tracking.
---

# StudyForge v1.7.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.7.0

- **Spaced-Repetition Review Queue:** Added `ReviewQueueItem` and `build_review_queue()` in `src/study_forge/tracker.py` plus the `study-forge queue` CLI subcommand to rank topics by urgency, score deficits, and review intervals.
- **In-Memory PDF Bytes & Export Helpers:** Added `export_markdown_to_pdf_bytes()` in `src/study_forge/generator/pdf_export.py` for stream-based PDF exports alongside file exports.
- **Targeted Weak-Topic Drill (`--weak-topics` & `--threshold`):** Added `--weak-topics` and `--threshold` flags to `study-forge generate` so practice and flashcard generation can auto-target your lowest-scoring topics from mastery tracking.
- **Test Suite:** `46` passing `pytest` tests across CLI workflows, session management, PyMuPDF PDF exports, evaluation, flashcards, ingestion, practice, and mastery tracking.
---

# StudyForge v1.8.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.8.0

- **PyMuPDF Import Cleanup & Workspace Hygiene:** Migrated deprecated `fitz` imports to `pymupdf` and added `*.code-workspace` to `.gitignore` for clean local workspace isolation.
- **Streamlit UI Parity (`app.py`):** Added the Spaced-Repetition Review Queue view, automatic weak-topic drill toggle and threshold slider, session rename/bundle controls, and PDF pack download support.
- **Batch Session Export & Tag Filtering:** Added `--tag` filtering and `--export-all <dir>` batch Markdown bundle export in `sessions.py` and the `study-forge sessions` CLI command.
- **Mock Exam Score Rollup & Mastery Logging:** Added `ExamRollup` and `summarize_exam_scores()` in `practice.py` along with elapsed-time tracking, score rollups, and one-click mastery logging in the Streamlit evaluation tab.
- **Test Suite:** `48` passing `pytest` tests across CLI workflows, session management, PyMuPDF PDF exports, evaluation, flashcards, ingestion, practice rollups, and mastery tracking.
---

# StudyForge v1.9.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.9.0

- **Mastery CSV & JSON Export (`feat/mastery-export-and-history`):** Added `export_mastery_csv()` and `export_mastery_json()` in `tracker.py`, `study-forge mastery --export <path>` in `cli.py`, unit tests in `tests/test_tracker.py`, and a **Download Mastery (.csv)** button in the Streamlit Mastery tab.
- **Live Mock Exam Countdown (`feat/live-mock-exam-countdown`):** Added `ExamTimerSnapshot` and `compute_exam_timer()` in `practice.py`, unit tests in `tests/test_practice.py`, and **Start / Pause / Reset Timer** controls with live countdown and overtime tracking in the Streamlit Evaluation tab.
- **Portable Session ZIP Backup & Restore (`feat/session-import-and-zip-backup`):** Added `export_sessions_zip()` and `import_sessions_zip()` in `sessions.py`, `--export-zip`, `--import-zip`, and `--overwrite` CLI options in `cli.py`, and round-trip backup/restore tests in `tests/test_cli_sessions_exports.py`.
- **Test Suite:** `51` passing `pytest` tests across CLI workflows, session exports and ZIP backups, weak-topic targeting, answer evaluation, flashcard exports, document ingestion, PyMuPDF PDF exports, practice rollups and timer logic, and mastery tracking.
---

# StudyForge v1.10.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.10.0

- **Mastery Analytics Chart (`feat/mastery-analytics-chart`):** Added `build_mastery_chart_rows()` in `tracker.py`, unit tests in `tests/test_tracker.py`, and a weakest-first Streamlit bar chart (`st.bar_chart`) with status breakdown table in the Mastery tab.
- **Flashcard Study Mode UI (`feat/flashcard-study-mode-ui`):** Added `FlashcardDeckState` and `advance_flashcard_deck()` in `practice.py`, unit tests in `tests/test_practice.py`, and an interactive flip-card deck with **Reveal Answer**, **Again / Good / Easy**, and **Reset Deck** controls in `app.py`.
- **Multi-Session Merging (`feat/merge-study-sessions`):** Added `merge_sessions()` in `sessions.py` with tag deduplication and combined Markdown sections, `study-forge sessions --merge <ids> --title <name>` in `cli.py`, and round-trip tests in `tests/test_sessions.py`.
- **Test Suite & CI:** `53` passing `pytest` tests plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.11.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.11.0

- **Flashcard-to-Mastery Sync (`feat/flashcard-to-mastery-sync`):** Added `compute_deck_score()` in `practice.py`, unit tests in `tests/test_practice.py`, and a **Log Deck Score to Mastery** control in Streamlit wired directly to `record_attempt()`.
- **CLI Merge Workflow & Tests (`feat/cli-merge-session-tests` & `cli.py`):** Wired `--merge` and `--title` on `study-forge sessions` and added end-to-end CLI tests in `tests/test_cli_sessions_exports.py` covering happy path, fewer than two IDs, and missing session IDs.
- **Study Streak & Daily Goal (`feat/streak-and-daily-goal`):** Added `compute_study_streak()` in `tracker.py`, unit tests in `tests/test_tracker.py`, and **Current Streak (days)** / **Today's Attempts** metrics in the Streamlit Mastery tab.
- **Test Suite & CI:** `56` passing `pytest` tests plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.12.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.12.0

- **Daily Goal Progress Bar (`feat/daily-goal-progress-bar`):** Added `compute_daily_goal_progress()` in `tracker.py`, unit tests in `tests/test_tracker.py`, and a configurable **Daily Attempt Goal** progress bar in the Streamlit Mastery tab.
- **Streamlit Merge Sessions UI (`feat/streamlit-merge-sessions-ui`):** Added `format_merged_session_filename()` in `sessions.py`, unit tests in `tests/test_sessions.py`, and a **Merge Selected Sessions** panel with Markdown download in `app.py`.
- **Merged Session PDF Export (`feat/merged-session-pdf-export`):** Added optional `--pdf <output_path>` to `study-forge sessions --merge` in `cli.py` with end-to-end CLI tests in `tests/test_cli_sessions_exports.py`.
- **Test Suite & CI:** `59` passing `pytest` tests plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.13.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.13.0

- **CLI Streak & Daily Goal Summary (`feat/cli-streak-and-goal`):** Added `--daily-goal` to `study-forge mastery` in `src/study_forge/cli.py` printing streak and daily attempt progress, with CLI test coverage in `tests/test_cli.py`.
- **Session Kind Filtering:** Added `filter_sessions_by_kind()` in `src/study_forge/sessions.py`, unit tests in `tests/test_sessions.py`, and kind filtering wiring in `app.py`.
- **CLI Merged Session PDF Export:** Wired `sessions --merge --pdf` to `export_markdown_to_pdf()` in `src/study_forge/cli.py` with end-to-end verification in `tests/test_cli_sessions_exports.py`.
- **Test Suite & CI:** `61` passing `pytest` tests plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.14.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.14.0

- **Weak-Topic Plan Limit (`feat/weak-topic-queue-limit-flag`):** Added optional `--limit` to `study-forge plan` in `src/study_forge/cli.py` and CLI test coverage in `tests/test_cli.py`.
- **CLI Session Kind Filtering (`feat/cli-sessions-kind-filter`):** Wired `filter_sessions_by_kind()` into the `sessions` listing path in `src/study_forge/cli.py` with tests in `tests/test_cli_sessions_exports.py`.
- **Streamlit Merged Session PDF Download (`feat/streamlit-merged-pdf-download`):** Added `render_merged_session_pdf_bytes()` in `src/study_forge/pdf_export.py`, **Download Merged PDF** button in `app.py`, and unit tests in `tests/test_pdf_export.py`.
- **Test Suite & CI:** `63` passing `pytest` tests plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.15.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.15.0

- **PyMuPDF Warning Cleanup (`chore/pymupdf-warning-cleanup`):** Replaced deprecated `fitz` usage with `pymupdf` in `src/study_forge/pdf_export.py` for a zero-warning test run.
- **Unified PDF Export Pipeline (`refactor/reuse-generator-pdf-export`):** Delegated `render_merged_session_pdf_bytes()` to `export_markdown_to_pdf()` via a temporary directory so Streamlit PDF downloads share CLI formatting.
- **Due-Only Queue Filter (`feat/cli-plan-due-only-flag`):** Added `--due-only` to `study-forge queue` in `src/study_forge/cli.py` with CLI test coverage in `tests/test_cli.py`.
- **Test Suite & CI:** `64` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.16.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.16.0

- **Merged PDF Empty-Input Guard (`fix/merged-pdf-empty-body-guard`):** Hardened `render_merged_session_pdf_bytes()` in `src/study_forge/pdf_export.py` with fallback headings/body text and added regression tests in `tests/test_pdf_export.py`.
- **Plan JSON Output (`feat/cli-plan-json-output`):** Added `--json` to `study-forge plan` in `src/study_forge/cli.py` (preserving `--limit` slicing) with CLI test coverage in `tests/test_cli.py`.
- **Streamlit Due-Now Queue Toggle (`feat/streamlit-queue-due-only-toggle`):** Added a **Due now only** checkbox around the review queue controls in `app.py`.
- **Test Suite & CI:** `66` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.17.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.17.0

- **Deterministic Merged PDF Filenames (`fix/merged-pdf-deterministic-filename`):** Added `build_merged_pdf_filename()` in `src/study_forge/pdf_export.py` with unit tests in `tests/test_pdf_export.py`.
- **Queue JSON Output (`feat/cli-queue-json-output`):** Added `--json` to `study-forge queue` in `src/study_forge/cli.py` (preserving `--due-only` and `--limit`) with CLI test coverage in `tests/test_cli.py`.
- **Streamlit Queue Toggle Regression Guard (`test/streamlit-queue-toggle-guard`):** Added `tests/test_app_queue_toggle.py` verifying `queue_due_only_toggle`, `due_now`, and `py_compile app.py`.
- **Test Suite & CI:** `69` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.18.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.18.0

- **Merged PDF Slug Length Guard (`fix/merged-pdf-slug-length-guard`):** Capped `build_merged_pdf_filename()` slugs at 64 characters without trailing hyphens in `src/study_forge/pdf_export.py` with boundary tests in `tests/test_pdf_export.py`.
- **Sessions JSON Output (`feat/cli-sessions-json-output`):** Added `--json` to `study-forge sessions` in `src/study_forge/cli.py` (preserving `--kind` filtering) with CLI test coverage in `tests/test_cli_sessions_exports.py`.
- **Streamlit Merged PDF Filename Parity (`feat/streamlit-merged-pdf-filename-parity`):** Wired `build_merged_pdf_filename()` into `app.py` download controls and added regression guard coverage in `tests/test_app_queue_toggle.py`.
- **Test Suite & CI:** Passing `pytest` suite (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.19.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.19.0

- **Ollama Timeout & Fallback Guard (`fix/ollama-timeout-fallback-guard`):** Added `OllamaCallResult`, `classify_ollama_exception()`, and `call_ollama_with_fallback()` in `src/study_forge/ollama_guard.py` with unit tests in `tests/test_ollama_guard.py`.
- **Tracker Schema Validation Guard (`feat/tracker-schema-validation-guard`):** Added `TrackerLoadReport` and `load_json_records_safely()` in `src/study_forge/tracker_guard.py` with `STUDY_FORGE_DATA_DIR` isolation tests in `tests/test_tracker_guard.py`.
- **CLI JSON Parity Matrix (`test/cli-json-parity-matrix`):** Added parametrized contract tests in `tests/test_cli_json_parity_matrix.py` across `plan`, `queue`, and `sessions` `--json` outputs.
- **Test Suite & CI:** Passing `pytest` suite (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.20.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.20.0

- **Export Path Traversal Guard (`fix/export-path-traversal-guard`):** Added `resolve_safe_export_path()` in `src/study_forge/pdf_export.py` with traversal and backslash boundary tests in `tests/test_pdf_export.py`.
- **Local Doctor Diagnostics (`feat/cli-doctor-diagnostics`):** Added `DoctorReport` and `run_doctor()` in `src/study_forge/doctor.py` with health and corrupt-tracker tests in `tests/test_doctor.py`.
- **Release Smoke Matrix (`test/release-smoke-matrix`):** Added cross-layer smoke tests in `tests/test_release_smoke.py` covering `tracker_guard`, `doctor`, `ollama_guard`, `pdf_export`, and `app.py` compilation.
- **Test Suite & CI:** `88` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.21.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.21.0

- **CLI `doctor` Subcommand (`feat/cli-doctor-subcommand`):** Wired `run_doctor()` into `src/study_forge/cli.py` with `--json` output parity and non-zero exit codes when degraded, covered by `tests/test_cli_doctor.py`.
- **Streamlit Doctor Badge & Streak Fix (`feat/streamlit-doctor-status-badge`):** Added `render_workspace_health_badge()` and `resolve_safe_export_path` wiring in `app.py`, fixed `TopicMasteryRecord` attribute handling in `src/study_forge/tracker.py`, and added regression tests in `tests/test_app_doctor_wiring.py`.
- **Test Suite & CI:** Passing `pytest` suite (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.22.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.22.0

- **Auto-Quarantine in `study-forge doctor` (`feat/doctor-auto-quarantine-flag`):** Added `--quarantine` to `src/study_forge/cli.py` so corrupt tracker files snapshot to same-directory `.bak` files via `quarantine_corrupt_tracker()` and report `quarantine_backup` in text and `--json` output, tested in `tests/test_cli_doctor.py`.
- **Safe Export Destination Helper (`feat/pdf-export-safe-write-guard`):** Added `prepare_export_destination()` in `src/study_forge/pdf_export.py` combining `build_merged_pdf_filename()` and `resolve_safe_export_path()`, tested in `tests/test_pdf_export.py`.
- **Streak & Recovery Regression Matrix (`test/v122-cli-and-tracker-matrix`):** Fixed `TopicMasteryRecord` `history` handling in `compute_study_streak()` (`src/study_forge/tracker.py`) and added end-to-end matrix coverage in `tests/test_release_smoke.py`.
- **Test Suite & CI:** `97` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.23.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.23.0

- **Bounded `.bak` Retention Pruning (`feat/doctor-backup-retention-prune`):** Added `prune_tracker_backups()` in `src/study_forge/tracker_guard.py` to retain the newest `keep` `.bak` tracker snapshots inside `data_dir` without touching non-backup files, tested in `tests/test_tracker_guard.py`.
- **CLI Export Path Preview (`feat/cli-export-path-check`):** Added the `export-check` subcommand in `src/study_forge/cli.py` (with `--json` support) to dry-run `prepare_export_destination()` and confirm sanitized `.pdf` paths remain inside the export root, tested in `tests/test_cli_export.py`.
- **Line-Ending Normalization & Smoke Matrix (`chore/repo-eol-and-smoke-v123`):** Added `.gitattributes` LF/CRLF rules and extended `tests/test_release_smoke.py` with `test_v123_backup_retention_and_export_smoke`.
- **Test Suite & CI:** `101` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.24.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.24.0

- **Automated Retention Pruning in `doctor` (`feat/doctor-keep-backups-flag`):** Added `--keep-backups <int>` (validated `>= 0`) to `src/study_forge/cli.py` wired to `prune_tracker_backups()`, reporting `pruned_backups` in both text and `--json` output, tested in `tests/test_cli_doctor.py`.
- **Collision & Sanitization Metadata in `export-check` (`feat/export-check-overwrite-guard`):** Extended `_cmd_export_check()` in `src/study_forge/cli.py` to report `exists` and `sanitized` flags in both `--json` and text output, tested in `tests/test_cli_export.py`.
- **Release Gate & Smoke Matrix (`ci/verify-release-notes-and-eol`):** Added `test_v124_doctor_prune_and_export_matrix` in `tests/test_release_smoke.py` covering `doctor --quarantine --keep-backups`, `export-check --json`, `RELEASE_NOTES.md`, and `.gitattributes`.
- **Test Suite & CI:** `105` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.25.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.25.0

- **Atomic Backup Restore (`feat/tracker-restore-latest-backup`):** Added `restore_latest_backup()` in `src/study_forge/tracker_guard.py` to atomically restore the newest `*.bak` tracker snapshot via temp file and `os.replace`, returning the backup path used or `None` when none exist, tested in `tests/test_tracker_guard.py`.
- **Strict Exit Codes in `doctor --json` (`feat/cli-doctor-strict-exit`):** Added `--strict` to `src/study_forge/cli.py` so `study-forge doctor --json --strict` exits with code `1` when unhealthy (default behavior remains `0`), tested in `tests/test_cli_doctor.py`.
- **Full Recovery Lifecycle Matrix (`test/v125-recovery-and-cli-matrix`):** Added `test_v125_full_recovery_lifecycle_smoke` in `tests/test_release_smoke.py` covering `quarantine_corrupt_tracker()` -> `prune_tracker_backups()` -> `restore_latest_backup()` -> `doctor --json --strict`.
- **Test Suite & CI:** `109` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.26.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.26.0

- **Backup JSON Validation Guard (`feat/tracker-restore-validation`):** Added `validate_json: bool = True` to `restore_latest_backup()` in `src/study_forge/tracker_guard.py` to reject malformed `.bak` snapshots with `ValueError` before atomic replacement unless opted out, tested in `tests/test_tracker_guard.py`.
- **`restore` CLI Subcommand (`feat/cli-restore-backup-command`):** Added `study-forge restore` in `src/study_forge/cli.py` with `--target`, `--dry-run`, `--no-validate`, and `--json`, tested in `tests/test_cli_restore.py`.
- **Restore CLI & Release Notes Matrix (`test/v126-restore-cli-and-notes-matrix`):** Added `test_v126_restore_cli_and_validation_smoke` in `tests/test_release_smoke.py` covering invalid-JSON rejection (`rc == 2`), dry-run preview, atomic restore, `doctor --json --strict`, and `RELEASE_NOTES.md` parity.
- **Test Suite & CI:** `113` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.27.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.27.0

- **Centralized Backup Discovery (`feat/tracker-list-backups-helper`):** Added `list_tracker_backups()` in `src/study_forge/tracker_guard.py` and reused it across `restore_latest_backup()` and `_cmd_restore()` in `src/study_forge/cli.py`, tested in `tests/test_tracker_guard.py`.
- **Pre-Restore Snapshot Flag (`feat/restore-backup-current-flag`):** Added `--backup-current` to `study-forge restore` in `src/study_forge/cli.py` to snapshot an existing tracker file before overwriting and report `previous_backup` in `--json` and text output, tested in `tests/test_cli_restore.py`.
- **Restore Safety & Release Notes Matrix (`test/v127-restore-safety-and-notes-matrix`):** Added `test_v127_restore_safety_and_notes_smoke` in `tests/test_release_smoke.py` covering `list_tracker_backups()`, `restore --backup-current --json`, `doctor --json --strict`, and `RELEASE_NOTES.md` parity.
- **Test Suite & CI:** `116` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.

---

# StudyForge v1.28.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.28.0

- **Tracker Schema Validation (`feat/tracker-restore-schema-check`):** Added `require_list: bool = True` to `restore_latest_backup()` in `src/study_forge/tracker_guard.py` to reject non-list or non-object JSON backups before atomic replacement unless opted out, tested in `tests/test_tracker_guard.py`.
- **`backups` CLI Subcommand (`feat/cli-backups-list-command`):** Added `study-forge backups` in `src/study_forge/cli.py` with `--target`, `--limit`, and `--json`, tested in `tests/test_cli_backups.py`.
- **Backups CLI & Schema Matrix (`test/v128-backups-cli-and-notes-matrix`):** Added `test_v128_backups_cli_and_schema_smoke` in `tests/test_release_smoke.py` covering non-list schema rejection (`rc == 2`), `backups --limit 1 --json`, `restore --backup-current --json`, `doctor --json --strict`, and `RELEASE_NOTES.md` parity.
- **Test Suite & CI:** `119` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.29.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.29.0

- **Restore Schema Opt-Out (`feat/cli-restore-no-schema-check-flag`):** Added `--no-schema-check` to `study-forge restore` in `src/study_forge/cli.py` (with `--backup-current` parity), tested in `tests/test_cli_restore.py`.
- **Backup Pruning CLI (`feat/cli-prune-backups-command`):** Added `study-forge prune-backups` with `--target`, `--keep`, `--dry-run`, and `--json`, tested in `tests/test_cli_prune_backups.py`.
- **Mastery Chart Record Compatibility & Smoke Matrix (`test/v129-prune-and-schema-flag-matrix`):** Updated `build_mastery_chart_rows()` in `src/study_forge/tracker.py` to support Pydantic `TopicMasteryRecord` objects alongside `dict` entries (tested in `tests/test_tracker.py`), and added `test_v129_prune_and_schema_flag_smoke` in `tests/test_release_smoke.py`.
- **Test Suite & CI:** `122` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
---

# StudyForge v1.30.0

Local-first AI study and exam revision assistant built with Python 3.12, `uv`, Ollama, Pydantic, PyMuPDF, Streamlit, and `pytest`.

## What's New in v1.30.0

- **Restore From Snapshot (`feat/cli-restore-from-flag`):** Added `--from` (`from_backup`) to `study-forge restore` in `src/study_forge/cli.py` with path-traversal guards, JSON/schema validation, `--backup-current` parity, and CLI tests in `tests/test_cli_restore.py`.
- **Tracker Record Normalization (`feat/tracker-record-dict-normalization`):** Added `_get_stat()` in `src/study_forge/tracker.py` to normalize `TopicMasteryRecord` and `dict` stat access across mastery helpers, tested in `tests/test_tracker.py`.
- **Restore-From & Tracker Smoke Matrix (`test/v130-restore-from-and-tracker-matrix`):** Added `test_v130_restore_from_and_tracker_smoke` in `tests/test_release_smoke.py` covering `prune-backups --dry-run --json`, `restore --from`, `compute_study_streak()`, `doctor --json --strict`, and `RELEASE_NOTES.md` parity.
- **Test Suite & CI:** `125` passing `pytest` tests (0 warnings) plus `py_compile app.py` verification in GitHub Actions CI.
