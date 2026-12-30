from __future__ import annotations

import os
import pathlib

import argparse
import json
import sys
from pathlib import Path

from study_forge.doctor import run_doctor
from study_forge.pdf_export import prepare_export_destination
from study_forge.tracker_guard import list_tracker_backups, prune_tracker_backups, quarantine_corrupt_tracker, restore_latest_backup
from study_forge.config import get_settings
from study_forge.evaluation.answer_evaluator import evaluate_answer
from study_forge.generator.flashcards import (
    format_flashcards_anki,
    format_flashcards_csv,
    generate_flashcards,
)
from study_forge.generator.llm import LLMClientError, check_ollama_health, generate_text
from study_forge.generator.pdf_export import export_markdown_to_pdf
from study_forge.generator.questions import (
    format_answer_key_md,
    format_question_paper_md,
    generate_exam_questions,
)
from study_forge.generator.summaries import (
    extract_formulas,
    format_formula_sheet_md,
    generate_concept_summary,
)
from study_forge.sessions import (
    filter_sessions_by_kind,
    merge_sessions,
    delete_session,
    filter_sessions,
    export_all_sessions,
    export_sessions_zip,
    import_sessions_zip,
    format_session_bundle_md,
    list_sessions,
    load_session,
    rename_session,
)
from study_forge.ingestion.document_loader import load_documents
from study_forge.tracker import (
    compute_daily_goal_progress,
    compute_study_streak,
    build_review_queue,
    build_revision_plan,
    get_weak_topics,
    export_mastery_csv,
    export_mastery_json,
    load_mastery, record_attempt,
)


def _write_or_print(text: str, output: Path | None, label: str) -> None:
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text.strip() + "\n", encoding="utf-8")
        print(f"Saved {label} to {output}")
    else:
        print(text.strip())


def _add_scope_args(subparser: argparse.ArgumentParser) -> None:
    subparser.add_argument(
        "--extra-files",
        nargs="*",
        type=Path,
        default=[],
        help="Additional PDF, MD, or TXT files to combine into study context",
    )
    subparser.add_argument(
        "--pages",
        default=None,
        help="1-based PDF page range filter (e.g., '1-4, 7, 10-12')",
    )
    subparser.add_argument(
        "--syllabus",
        default=None,
        help="Comma-separated syllabus topics/keywords to scope extracted chunks",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="study-forge",
        description="StudyForge ? Local-First AI Study & Exam Revision Assistant",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor_parser = subparsers.add_parser("doctor", help="Inspect local data directory and tracker health")
    doctor_parser.add_argument("--data-dir", default=None, help="Override StudyForge data directory")
    doctor_parser.add_argument("--json", action="store_true", help="Emit JSON health report")
    doctor_parser.add_argument("--quarantine", action="store_true", help="Save a .bak snapshot if tracker JSON is corrupt")
    doctor_parser.add_argument("--keep-backups", type=int, default=None, help="Keep only the newest N .bak snapshots in data_dir")
    doctor_parser.add_argument("--strict", action="store_true", help="Exit with code 1 when unhealthy even with --json")
    export_check_parser = subparsers.add_parser("export-check", help="Preview safe resolved PDF export path for a topic")
    export_check_parser.add_argument("topic", help="Topic or pack label to sanitize")
    export_check_parser.add_argument("--out-dir", default="exports", help="Target export root directory")
    export_check_parser.add_argument("--json", action="store_true", help="Emit JSON result")
    restore_parser = subparsers.add_parser("restore", help="Restore the newest .bak tracker snapshot")
    restore_parser.add_argument("--target", default="attempts.json", help="Target tracker filename inside data dir")
    restore_parser.add_argument("--dry-run", action="store_true", help="Preview newest backup without modifying files")
    restore_parser.add_argument("--no-validate", action="store_true", help="Skip JSON validation on backup before restore")
    restore_parser.add_argument("--backup-current", action="store_true", help="Snapshot existing target file before overwriting")
    restore_parser.add_argument("--no-schema-check", action="store_true", help="Allow restoring JSON backups that are not a list of objects")
    restore_parser.add_argument("--from", dest="from_backup", default=None, help="Specific .bak snapshot filename inside data dir to restore")
    restore_parser.add_argument("--json", action="store_true", help="Emit JSON result")
    backups_parser = subparsers.add_parser("backups", help="List available .bak tracker snapshots")
    backups_parser.add_argument("--target", default="attempts.json", help="Target tracker filename inside data dir")
    backups_parser.add_argument("--limit", type=int, default=None, help="Maximum number of newest snapshots to show")
    backups_parser.add_argument("--json", action="store_true", help="Emit JSON result")
    prune_parser = subparsers.add_parser("prune-backups", help="Prune old .bak tracker snapshots")
    prune_parser.add_argument("--target", default="attempts.json", help="Target tracker filename inside data dir")
    prune_parser.add_argument("--keep", type=int, default=5, help="Number of newest backups to retain")
    prune_parser.add_argument("--dry-run", action="store_true", help="Preview backups that would be pruned without deleting")
    prune_parser.add_argument("--json", action="store_true", help="Emit JSON result")
    subparsers.add_parser("health", help="Check local Ollama server connectivity")

    ask_parser = subparsers.add_parser("ask", help="Generate a study explanation or revision prompt")
    ask_parser.add_argument("topic", help="Topic or study question")
    ask_parser.add_argument("--model", default=None, help="Override Ollama model name")
    ask_parser.add_argument("--output", type=Path, default=None, help="Save response to Markdown file")

    ingest_parser = subparsers.add_parser("ingest", help="Inspect chunks and metadata from PDF, MD, or TXT")
    ingest_parser.add_argument("file_path", type=Path, help="Path to source document")
    _add_scope_args(ingest_parser)

    gen_parser = subparsers.add_parser(
        "generate",
        help="Generate grounded summary, formulas, flashcards, or exam questions from a file",
    )
    gen_parser.add_argument("file_path", type=Path, help="Path to source PDF, MD, or TXT")
    _add_scope_args(gen_parser)
    gen_parser.add_argument(
        "--kind",
        choices=["summary", "formulas", "flashcards", "questions"],
        default="summary",
        help="Study artifact type to generate",
    )
    gen_parser.add_argument("--topic", default="Core Concepts", help="Target exam topic")
    gen_parser.add_argument("--count", type=int, default=6, help="Flashcard count")
    gen_parser.add_argument("--short-count", type=int, default=3, help="Short-answer question count")
    gen_parser.add_argument("--long-count", type=int, default=2, help="Long-answer question count")
    gen_parser.add_argument("--model", default=None, help="Override Ollama model name")
    gen_parser.add_argument(
        "--format",
        choices=["md", "csv", "anki"],
        default="md",
        help="Output format (md default; csv and anki apply to flashcards)",
    )
    gen_parser.add_argument("--output", type=Path, default=None, help="Optional output file path")
    gen_parser.add_argument("--formula-sheet", type=Path, default=None, help="Write formatted formula sheet to Markdown file")
    gen_parser.add_argument("--question-paper", type=Path, default=None, help="Write blind question paper (no model answers) to Markdown file")
    gen_parser.add_argument("--answer-key", type=Path, default=None, help="Write answer key with model answers to Markdown file")
    gen_parser.add_argument("--pdf", type=Path, default=None, help="Render generated study output to a PDF file")
    gen_parser.add_argument("--weak-topics", action="store_true", help="Auto-target weakest topics from mastery tracker")
    gen_parser.add_argument("--threshold", type=float, default=75.0, help="Mastery threshold used with --weak-topics")

    eval_parser = subparsers.add_parser("evaluate", help="Evaluate a practice answer and optionally log score")
    eval_parser.add_argument("--topic", required=True, help="Topic name")
    eval_parser.add_argument("--question", required=True, help="Exam question text")
    eval_parser.add_argument("--answer", required=True, help="Student answer text")
    eval_parser.add_argument("--model-answer", default="", help="Reference/model answer")
    eval_parser.add_argument("--file", dest="file_path", type=Path, default=None, help="Optional grounding source file")
    eval_parser.add_argument("--pages", default=None, help="1-based PDF page range filter for grounding file")
    eval_parser.add_argument("--syllabus", default=None, help="Comma-separated syllabus topics for grounding file")
    eval_parser.add_argument("--max-marks", type=float, default=10.0, help="Maximum marks for question")
    eval_parser.add_argument("--model", default=None, help="Override Ollama model name")
    eval_parser.add_argument("--record", action="store_true", help="Record resulting score_pct in mastery tracker")

    score_parser = subparsers.add_parser("score", help="Record a topic practice score (0-100)")
    score_parser.add_argument("topic", help="Topic name")
    score_parser.add_argument("score_pct", type=float, help="Score percentage (0 to 100)")

    mastery_parser = subparsers.add_parser("mastery", help="Display recorded topic mastery")
    mastery_parser.add_argument("--daily-goal", type=int, default=5, help="Daily attempt target for mastery summary")

    plan_parser = subparsers.add_parser("plan", help="Show prioritized revision plan for weak topics")
    plan_parser.add_argument("--threshold", type=float, default=75.0, help="Mastery threshold percentage")
    plan_parser.add_argument("--limit", type=int, default=None, help="Maximum revision plan items to display")
    plan_parser.add_argument("--json", action="store_true", help="Output revision plan as JSON")
    queue_parser = subparsers.add_parser("queue", help="Show prioritized spaced-repetition review queue")
    queue_parser.add_argument("--threshold", type=float, default=75.0, help="Target mastery percentage threshold")
    queue_parser.add_argument("--limit", type=int, default=10, help="Maximum queue items to display")
    queue_parser.add_argument("--due-only", action="store_true", help="Only show topics currently due for review")
    queue_parser.add_argument("--json", action="store_true", help="Output review queue as JSON")

    sessions_parser = subparsers.add_parser("sessions", help="List, inspect, or delete saved study sessions")
    sessions_parser.add_argument("--list", action="store_true", help="List saved sessions")
    sessions_parser.add_argument("--show", default=None, help="Print details and Markdown output for a session_id")
    sessions_parser.add_argument("--delete", default=None, help="Delete a saved session by session_id")
    sessions_parser.add_argument("--query", default="", help="Filter sessions by topic, tag, or source")
    sessions_parser.add_argument("--kind", default="all", help="Filter sessions by kind (e.g., flashcards, questions)")
    sessions_parser.add_argument("--rename", default=None, help="Rename a session's topic (requires --session-id)")
    sessions_parser.add_argument("--session-id", default=None, help="Target session_id for --rename or --bundle")
    sessions_parser.add_argument("--tags", default=None, help="Comma-separated tags when renaming a session")
    sessions_parser.add_argument("--bundle", type=Path, default=None, help="Export full session bundle Markdown to file")
    sessions_parser.add_argument("--tag", default="", help="Filter sessions by exact tag (case-insensitive)")
    sessions_parser.add_argument("--export-all", type=Path, default=None, help="Batch-export matching sessions as Markdown bundles into directory")
    sessions_parser.add_argument("--export-zip", type=Path, default=None, help="Export matching sessions to a ZIP backup archive")
    sessions_parser.add_argument("--import-zip", type=Path, default=None, help="Import saved sessions from a ZIP backup archive")
    sessions_parser.add_argument("--overwrite", action="store_true", help="Overwrite existing sessions when importing from ZIP")
    sessions_parser.add_argument("--merge", default="", help="Comma-separated session IDs to merge")
    sessions_parser.add_argument("--title", default="", help="Title for the merged session")
    sessions_parser.add_argument("--pdf", default="", help="Optional output PDF path for merged session")
    sessions_parser.add_argument("--json", action="store_true", help="Output sessions as JSON")

    return parser


def _cmd_doctor(args) -> int:
    data_dir = Path(
        os.environ.get("STUDY_FORGE_DATA_DIR")
        or getattr(args, "data_dir", None)
        or (Path.cwd() / "data")
    )
    report = run_doctor(data_dir)
    keep_backups = getattr(args, "keep_backups", None)
    if keep_backups is not None and keep_backups < 0:
        print("Error: --keep-backups must be >= 0")
        return 2

    backup_path = None
    if getattr(args, "quarantine", False) and report.tracker_corrupt:
        snap = quarantine_corrupt_tracker(Path(report.tracker_file))
        backup_path = str(snap) if snap is not None else None

    pruned_backups: list[str] | None = None
    if keep_backups is not None:
        removed = prune_tracker_backups(data_dir, keep=keep_backups)
        pruned_backups = [str(p) for p in removed]

    if getattr(args, "json", False):
        payload = report.to_dict()
        if getattr(args, "quarantine", False):
            payload["quarantine_backup"] = backup_path
        if pruned_backups is not None:
            payload["pruned_backups"] = pruned_backups
        print(json.dumps(payload, indent=2))
        if getattr(args, "strict", False) and not report.healthy:
            return 1
        return 0

    status = "OK" if report.healthy else "DEGRADED"
    print(
        f"[{status}] data_dir={report.data_dir} writable={report.data_dir_writable} "
        f"tracker_corrupt={report.tracker_corrupt} records={report.tracker_records_count} "
        f"dropped={report.tracker_dropped_count}"
    )
    if report.tracker_error:
        print(f"tracker_error: {report.tracker_error}")
    if backup_path:
        print(f"quarantine_backup: {backup_path}")
    if pruned_backups is not None:
        print(f"pruned_backups: {len(pruned_backups)}")
    return 0 if report.healthy else 1


def _cmd_export_check(args) -> int:
    base_dir = Path(args.out_dir)
    resolved = prepare_export_destination(base_dir, args.topic)
    exists = resolved.exists()
    raw_stem = args.topic[:-4] if args.topic.lower().endswith(".pdf") else args.topic
    sanitized = resolved.stem != raw_stem
    if getattr(args, "json", False):
        print(
            json.dumps(
                {
                    "topic": args.topic,
                    "base_dir": str(base_dir.resolve()),
                    "resolved_path": str(resolved),
                    "filename": resolved.name,
                    "exists": exists,
                    "sanitized": sanitized,
                },
                indent=2,
            )
        )
        return 0
    flags = []
    if exists:
        flags.append("exists")
    if sanitized:
        flags.append("sanitized")
    suffix = f" ({', '.join(flags)})" if flags else ""
    print(f"[OK] {resolved}{suffix}")
    return 0


def _cmd_prune_backups(args) -> int:
    data_dir = Path(os.environ.get("STUDY_FORGE_DATA_DIR", "data"))
    target_name = args.target
    keep = max(0, int(args.keep))
    snapshots = list_tracker_backups(data_dir, target_name=target_name)
    candidates = snapshots[keep:] if keep > 0 else snapshots

    if getattr(args, "dry_run", False):
        pruned = [str(p) for p in candidates]
        if getattr(args, "json", False):
            print(
                json.dumps(
                    {
                        "dry_run": True,
                        "target": target_name,
                        "keep": keep,
                        "count": len(pruned),
                        "pruned": pruned,
                    },
                    indent=2,
                )
            )
        else:
            print(f"[DRY-RUN] Would prune {len(pruned)} backup(s) for {target_name}")
        return 0

    try:
        pruned_paths = prune_tracker_backups(data_dir, keep=keep)
    except TypeError:
        pruned_paths = prune_tracker_backups(data_dir, keep_backups=keep)
    pruned = [str(p) for p in pruned_paths]
    if getattr(args, "json", False):
        print(
            json.dumps(
                {
                    "dry_run": False,
                    "target": target_name,
                    "keep": keep,
                    "count": len(pruned),
                    "pruned": pruned,
                },
                indent=2,
            )
        )
    else:
        print(f"[OK] Pruned {len(pruned)} backup(s) for {target_name}")
    return 0


def _cmd_backups(args) -> int:
    data_dir = Path(os.environ.get("STUDY_FORGE_DATA_DIR", "data"))
    target_name = args.target
    snapshots = list_tracker_backups(data_dir, target_name=target_name)
    if args.limit is not None and args.limit >= 0:
        snapshots = snapshots[: args.limit]

    entries = [
        {
            "path": str(p),
            "name": p.name,
            "size_bytes": p.stat().st_size,
            "mtime": p.stat().st_mtime,
        }
        for p in snapshots
    ]

    if getattr(args, "json", False):
        print(json.dumps({"target": target_name, "count": len(entries), "backups": entries}, indent=2))
    else:
        if not entries:
            print(f"[EMPTY] No .bak snapshots found for {target_name}")
        else:
            for item in entries:
                print(f"{item['name']} ({item['size_bytes']} bytes)")
    return 0


def _cmd_restore(args) -> int:
    import shutil
    data_dir = Path(os.environ.get("STUDY_FORGE_DATA_DIR", "data"))
    from_backup = getattr(args, "from_backup", None)
    if from_backup is not None:
        target_name = getattr(args, "target", "attempts.json")
        clean_name = Path(from_backup).name
        if clean_name != from_backup or Path(from_backup).is_absolute():
            payload = {
                "restored": False,
                "target": str(data_dir / target_name),
                "source_backup": None,
                "previous_backup": None,
                "error": f"Invalid backup filename (must stay inside data dir): {from_backup}",
            }
            if getattr(args, "json", False):
                print(json.dumps(payload, indent=2))
            else:
                print(f"[ERROR] {payload['error']}")
            return 2

        chosen_backup = data_dir / clean_name
        if not chosen_backup.exists() or not chosen_backup.is_file():
            payload = {
                "restored": False,
                "target": str(data_dir / target_name),
                "source_backup": str(chosen_backup),
                "previous_backup": None,
                "error": f"Backup snapshot not found: {clean_name}",
            }
            if getattr(args, "json", False):
                print(json.dumps(payload, indent=2))
            else:
                print(f"[ERROR] {payload['error']}")
            return 2

        if not getattr(args, "no_validate", False):
            try:
                parsed_backup = json.loads(chosen_backup.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                payload = {
                    "restored": False,
                    "target": str(data_dir / target_name),
                    "source_backup": str(chosen_backup),
                    "previous_backup": None,
                    "error": f"Backup snapshot failed JSON validation: {exc}",
                }
                if getattr(args, "json", False):
                    print(json.dumps(payload, indent=2))
                else:
                    print(f"[ERROR] {payload['error']}")
                return 2
            if not getattr(args, "no_schema_check", False) and (
                not isinstance(parsed_backup, list)
                or any(not isinstance(item, dict) for item in parsed_backup)
            ):
                payload = {
                    "restored": False,
                    "target": str(data_dir / target_name),
                    "source_backup": str(chosen_backup),
                    "previous_backup": None,
                    "error": "Backup snapshot failed schema validation (expected list of objects)",
                }
                if getattr(args, "json", False):
                    print(json.dumps(payload, indent=2))
                else:
                    print(f"[ERROR] {payload['error']}")
                return 2

        target_path = data_dir / target_name
        previous_backup = None
        if getattr(args, "backup_current", False) and target_path.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            prev_path = data_dir / f"{target_name}.{stamp}.bak"
            shutil.copy2(target_path, prev_path)
            previous_backup = str(prev_path)

        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(chosen_backup, target_path)
        payload = {
            "restored": True,
            "target": str(target_path),
            "source_backup": str(chosen_backup),
            "previous_backup": previous_backup,
        }
        if getattr(args, "json", False):
            print(json.dumps(payload, indent=2))
        else:
            print(f"[OK] Restored {chosen_backup.name} -> {target_path}")
        return 0
    target_name = args.target
    candidates = list_tracker_backups(data_dir, target_name=target_name)
    latest = candidates[0] if candidates else None

    if getattr(args, "dry_run", False):
        payload = {
            "dry_run": True,
            "target": target_name,
            "backup": str(latest) if latest else None,
            "found": latest is not None,
        }
        if getattr(args, "json", False):
            print(json.dumps(payload, indent=2))
        else:
            print(f"[DRY-RUN] target={target_name} backup={latest}")
        return 0 if latest else 1

    previous_backup: str | None = None
    target_path = data_dir / target_name
    source_backup = latest
    if getattr(args, "backup_current", False) and target_path.exists() and target_path.is_file():
        snap = quarantine_corrupt_tracker(target_path)
        previous_backup = str(snap) if snap is not None else None

    try:
        if source_backup is not None and previous_backup is not None:
            import shutil

            if not getattr(args, "no_validate", False):
                try:
                    parsed_backup = json.loads(source_backup.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError(f"Backup snapshot failed JSON validation: {source_backup.name}") from exc
                if not getattr(args, "no_schema_check", False) and (
                    not isinstance(parsed_backup, list)
                    or any(not isinstance(item, dict) for item in parsed_backup)
                ):
                    raise ValueError(
                        f"Backup snapshot failed schema validation (expected list of objects): {source_backup.name}"
                    )
            tmp_dest = data_dir / f".{target_name}.restore.tmp"
            shutil.copy2(source_backup, tmp_dest)
            os.replace(tmp_dest, target_path)
            restored = source_backup
        else:
            restored = restore_latest_backup(
                data_dir,
                target_name=target_name,
                validate_json=not getattr(args, "no_validate", False),
                require_list=not getattr(args, "no_schema_check", False),
            )
    except ValueError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"restored": False, "target": target_name, "error": str(exc)}, indent=2))
        else:
            print(f"[ERROR] {exc}")
        return 2

    if restored is None:
        if getattr(args, "json", False):
            print(json.dumps({"restored": False, "target": target_name, "backup": None}, indent=2))
        else:
            print(f"[MISS] No .bak snapshot found for {target_name}")
        return 1

    if getattr(args, "json", False):
        print(
            json.dumps(
                {
                    "restored": True,
                    "target": str(data_dir / target_name),
                    "backup": str(restored),
                    "previous_backup": previous_backup,
                },
                indent=2,
            )
        )
    else:
        suffix = f" (saved previous to {previous_backup})" if previous_backup else ""
        print(f"[OK] Restored {target_name} from {restored}{suffix}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "prune-backups":
        return _cmd_prune_backups(args)
    if args.command == "backups":
        return _cmd_backups(args)
    if args.command == "restore":
        return _cmd_restore(args)
    if args.command == "export-check":
        return _cmd_export_check(args)
    if args.command == "doctor":
        return _cmd_doctor(args)
    if args.command == "health":
        ok, message = check_ollama_health(settings)
        print(message)
        return 0 if ok else 1

    if args.command == "ask":
        system_prompt = (
            "You are StudyForge, an exam-focused study assistant. "
            "Prioritize exact technical accuracy, clear structure, and exam readiness. "
            "If specific context or sources are not provided, state assumptions clearly."
        )
        prompt = f"Provide concise, exam-oriented study notes for: {args.topic.strip()}"
        try:
            content = generate_text(
                prompt,
                system_prompt=system_prompt,
                model=args.model,
                settings=settings,
            )
        except (LLMClientError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        _write_or_print(content, args.output, "study notes")
        return 0

    if args.command == "ingest":
        try:
            sources = [args.file_path, *args.extra_files]
            doc = load_documents(sources, pages=args.pages, syllabus_topics=args.syllabus)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(
            f"Loaded '{doc.source_name}' ({doc.file_type}) | "
            f"pages={doc.page_count} | chunks={len(doc.chunks)}"
        )
        for chunk in doc.chunks[:5]:
            loc = f"Page {chunk.page_number}" if chunk.page_number is not None else chunk.section_title
            print(f"  [{chunk.chunk_id}] ({chunk.source_name}) {loc}: {chunk.text[:90]}...")
        return 0

    if args.command == "generate":
        try:
            sources = [args.file_path, *args.extra_files]
            doc = load_documents(sources, pages=args.pages, syllabus_topics=args.syllabus)
            if args.weak_topics:
                weak = get_weak_topics(threshold=args.threshold, settings=settings)
                if weak:
                    target_topic = ", ".join(r.topic for r in weak[:3])
                else:
                    target_topic = args.topic
            else:
                target_topic = args.topic
            if args.kind == "summary":
                rendered = generate_concept_summary(doc, topic=target_topic, model=args.model, settings=settings)
            elif args.kind == "formulas":
                rendered = extract_formulas(doc, topic=target_topic, model=args.model, settings=settings)
                if args.formula_sheet is not None:
                    _write_or_print(format_formula_sheet_md(target_topic, rendered), args.formula_sheet, "formula sheet")
            elif args.kind == "flashcards":
                deck = generate_flashcards(
                    doc,
                    topic=target_topic,
                    count=args.count,
                    model=args.model,
                    settings=settings,
                )
                if args.format == "csv":
                    rendered = format_flashcards_csv(deck)
                elif args.format == "anki":
                    rendered = format_flashcards_anki(deck)
                else:
                    lines = [f"# Flashcards: {deck.topic}", ""]
                    for idx, card in enumerate(deck.cards, start=1):
                        lines.append(f"## Card {idx} ({card.source_ref})")
                        lines.append(f"- **Front:** {card.front}")
                        lines.append(f"- **Back:** {card.back}")
                        lines.append("")
                    rendered = "\n".join(lines).strip()
            else:
                qset = generate_exam_questions(
                    doc,
                    topic=target_topic,
                    short_count=args.short_count,
                    long_count=args.long_count,
                    model=args.model,
                    settings=settings,
                )
                lines = [f"# Exam Questions: {qset.topic}", ""]
                for idx, q in enumerate(qset.questions, start=1):
                    lines.append(f"## Q{idx} [{q.question_type.upper()} | {q.marks} Marks | {q.source_ref}]")
                    lines.append(q.question)
                    lines.append("")
                    lines.append(f"**Model Answer:** {q.model_answer}")
                    lines.append("")
                if args.question_paper is not None:
                    _write_or_print(format_question_paper_md(qset), args.question_paper, "question paper")
                if args.answer_key is not None:
                    _write_or_print(format_answer_key_md(qset), args.answer_key, "answer key")
                rendered = "\n".join(lines).strip()
        except (FileNotFoundError, ValueError, LLMClientError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        if args.pdf is not None:
            try:
                saved_pdf = export_markdown_to_pdf(rendered, args.pdf)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"Saved {args.kind} PDF to {saved_pdf}")
        _write_or_print(rendered, args.output, args.kind)
        return 0

    if args.command == "evaluate":
        try:
            source_doc = (
                load_documents([args.file_path], pages=args.pages, syllabus_topics=args.syllabus)
                if args.file_path
                else None
            )
            ev = evaluate_answer(
                question=args.question,
                student_answer=args.answer,
                topic=args.topic,
                max_marks=args.max_marks,
                model_answer=args.model_answer,
                document=source_doc,
                model=args.model,
                settings=settings,
            )
        except (FileNotFoundError, ValueError, LLMClientError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        print(
            f"Topic: {ev.topic} | Score: {ev.score_pct}% "
            f"({ev.awarded_marks}/{ev.max_marks}) | Verdict: {ev.verdict}"
        )
        if ev.missing_points:
            print("Missing / Unverified Points:")
            for pt in ev.missing_points:
                print(f"  - {pt}")
        if ev.corrections:
            print(f"Corrections: {ev.corrections}")
        if ev.improved_answer:
            print(f"Improved Answer: {ev.improved_answer}")

        if args.record:
            record_attempt(ev.topic, ev.score_pct, settings=settings)
            print(f"Recorded {ev.score_pct}% for '{ev.topic}'.")
        return 0

    if args.command == "score":
        try:
            records = record_attempt(args.topic, args.score_pct, settings=settings)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        rec = records[args.topic.strip()]
        print(
            f"Recorded '{rec.topic}': last={rec.last_score}%, "
            f"best={rec.best_score}%, avg={rec.average_score}%, attempts={rec.attempts}"
        )
        return 0

    if args.command == "mastery":
        _streak = compute_study_streak(settings=settings)
        _goal = compute_daily_goal_progress(_streak["attempts_today"], target=int(getattr(args, "daily_goal", 5)))
        _status = "Goal Met!" if _goal["goal_met"] else f'{_goal["remaining"]} left'
        print(f'Streak: {_streak["current_streak"]} day(s) | Today: {_goal["attempts_today"]}/{_goal["target"]} attempts ({_status})')
        if getattr(args, "export", None) is not None:
            out_path: Path = args.export
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if out_path.suffix.lower() == ".csv":
                out_path.write_text(export_mastery_csv(settings=settings), encoding="utf-8")
            else:
                out_path.write_text(export_mastery_json(settings=settings), encoding="utf-8")
            print(f"Exported mastery records to {out_path}")
            return 0
        records = load_mastery(settings=settings)
        if not records:
            print("No mastery records found yet.")
            return 0
        for rec in records.values():
            print(
                f"{rec.topic}: avg={rec.average_score}% | best={rec.best_score}% | "
                f"last={rec.last_score}% | attempts={rec.attempts}"
            )
        return 0

    if args.command == "queue":
        items = build_review_queue(threshold=args.threshold, max_items=args.limit, settings=settings)
        if getattr(args, "due_only", False):
            items = [item for item in items if getattr(item, "due_now", False)]
        if getattr(args, "json", False):
            payload = [
                it.to_dict() if hasattr(it, "to_dict") else getattr(it, "__dict__", str(it))
                for it in items
            ]
            print(json.dumps(payload, indent=2, default=str))
            return 0
        if not items:
            print("No topics in review queue.")
            return 0
        for item in items:
            due_tag = "DUE" if item.due_now else "UPCOMING"
            print(
                f"{item.rank}. [{due_tag}] {item.topic} | urgency={item.urgency_score} "
                f"| avg={item.average_score}% | last={item.last_score}% | interval={item.recommended_interval_days}d"
            )
            print(f"   Action: {item.suggested_action}")
        return 0

    if args.command == "plan":
        recs = build_revision_plan(threshold=args.threshold, settings=settings)
        limit = getattr(args, "limit", None)
        if limit is not None and limit >= 0:
            recs = recs[:limit]
        if getattr(args, "json", False):
            payload = [
                r.to_dict() if hasattr(r, "to_dict") else getattr(r, "__dict__", str(r))
                for r in recs
            ]
            print(json.dumps(payload, indent=2, default=str))
            return 0
        if not recs:
            print(f"No topics below {args.threshold}% threshold.")
            return 0
        for item in recs:
            print(
                f"#{item.priority} {item.topic} (avg={item.average_score}%, last={item.last_score}%): "
                f"{item.suggested_action}"
            )
        return 0

    if args.command == "sessions":
        if args.rename:
            if not args.session_id:
                print("Error: --session-id is required with --rename.", file=sys.stderr)
                return 1
            parsed_tags = (
                [t.strip() for t in args.tags.split(",") if t.strip()]
                if args.tags is not None
                else None
            )
            try:
                updated = rename_session(args.session_id, args.rename, new_tags=parsed_tags, settings=settings)
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"Renamed session '{updated.session_id}' to '{updated.topic}'.")
            return 0
        if args.bundle is not None:
            if not args.session_id:
                print("Error: --session-id is required with --bundle.", file=sys.stderr)
                return 1
            try:
                sess = load_session(args.session_id, settings=settings)
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            _write_or_print(format_session_bundle_md(sess), args.bundle, "session bundle")
            return 0
        if args.delete:
            deleted = delete_session(args.delete, settings=settings)
            if not deleted:
                print(f"Error: Session '{args.delete}' not found.", file=sys.stderr)
                return 1
            print(f"Deleted session '{args.delete}'.")
            return 0
        if args.show:
            try:
                sess = load_session(args.show, settings=settings)
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"ID: {sess.session_id} | Topic: {sess.topic} | Kind: {sess.kind} | Created: {sess.created_at}")
            if sess.tags:
                print(f"Tags: {', '.join(sess.tags)}")
            if sess.markdown_output:
                print("")
                print(sess.markdown_output)
            return 0
        if args.export_all is not None:
            exported = export_all_sessions(
                args.export_all,
                query=args.query,
                kind=args.kind,
                tag=args.tag,
                settings=settings,
            )
            if not exported:
                print("No matching saved sessions to export.")
                return 0
        if getattr(args, "export_zip", None) is not None:
            zip_ids = export_sessions_zip(
                args.export_zip,
                query=args.query,
                kind=args.kind,
                tag=args.tag,
                settings=settings,
            )
            if not zip_ids:
                print("No matching saved sessions to archive.")
                return 0
            print(f"Exported {len(zip_ids)} session(s) to {args.export_zip}")
            return 0
        if getattr(args, "merge", ""):
            ids = [x.strip() for x in args.merge.split(",") if x.strip()]
            try:
                merged = merge_sessions(ids, title=args.title or "Merged Study Session", settings=settings)
                pdf_path = getattr(args, "pdf", "").strip()
                if pdf_path:
                    out_pdf = pathlib.Path(pdf_path)
                    out_pdf.parent.mkdir(parents=True, exist_ok=True)
                    saved_pdf = export_markdown_to_pdf(merged.markdown_output, out_pdf)
                    print(f"Merged {len(ids)} sessions into '{merged.session_id}' ({merged.topic}) -> {saved_pdf}")
                    return 0
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"Merged {len(ids)} sessions into '{merged.session_id}' ({merged.topic})")
            return 0
        if getattr(args, "import_zip", None) is not None:
            try:
                imported = import_sessions_zip(
                    args.import_zip,
                    overwrite=bool(getattr(args, "overwrite", False)),
                    settings=settings,
                )
            except FileNotFoundError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            print(f"Imported {len(imported)} session(s) from {args.import_zip}")
            return 0
            print(f"Exported {len(exported)} session bundle(s) to {args.export_all}")
            return 0
        matches = filter_sessions(
            list_sessions(settings=settings),
            query=args.query,
            kind=args.kind,
            tag=args.tag,
        )
        matches = filter_sessions_by_kind(matches, getattr(args, "kind", "all"))
        if getattr(args, "json", False):
            records = locals().get('sessions') or locals().get('items') or locals().get('entries') or []
            payload = [
                r.to_dict() if hasattr(r, "to_dict") else getattr(r, "__dict__", str(r))
                for r in records
            ]
            print(json.dumps(payload, indent=2, default=str))
            return 0
        if not matches:
            print("No matching saved sessions found.")
            return 0
        for s in matches:
            tag_str = f" [{', '.join(s.tags)}]" if s.tags else ""
            print(f"{s.session_id}: {s.topic} ({s.kind}){tag_str} ? {s.created_at}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
