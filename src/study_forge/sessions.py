from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from study_forge.config import Settings, get_settings


class StudySession(BaseModel):
    session_id: str
    topic: str
    kind: str = "study_pack"
    sources: list[str] = Field(default_factory=list)
    markdown_output: str = ""
    tags: list[str] = Field(default_factory=list)
    cards: list[dict] = Field(default_factory=list)
    questions: list[dict] = Field(default_factory=list)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


def build_session_id(topic: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", topic.strip().lower()).strip("_") or "study_pack"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{slug}_{stamp}"


def _session_path(session_id: str, settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    safe_id = re.sub(r"[^a-zA-Z0-9_\-]", "", session_id.strip())
    if not safe_id:
        raise ValueError("session_id must not be empty.")
    return cfg.sessions_dir / f"{safe_id}.json"


def save_session(session: StudySession, settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    cfg.sessions_dir.mkdir(parents=True, exist_ok=True)
    path = _session_path(session.session_id, cfg)
    path.write_text(
        json.dumps(session.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return path


def list_sessions(settings: Settings | None = None) -> list[StudySession]:
    cfg = settings or get_settings()
    if not cfg.sessions_dir.exists():
        return []
    sessions: list[StudySession] = []
    for path in cfg.sessions_dir.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            sessions.append(StudySession.model_validate(data))
        except Exception:
            continue
    return sorted(sessions, key=lambda s: s.created_at, reverse=True)


def load_session(session_id: str, settings: Settings | None = None) -> StudySession:
    path = _session_path(session_id, settings)
    if not path.exists():
        raise FileNotFoundError(f"Session '{session_id}' not found.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return StudySession.model_validate(data)


def delete_session(session_id: str, settings: Settings | None = None) -> bool:
    path = _session_path(session_id, settings)
    if not path.exists():
        return False
    path.unlink()
    return True

def filter_sessions(
    sessions: list[StudySession],
    query: str = "",
    kind: str = "all",
    tag: str = "",
) -> list[StudySession]:
    q = query.strip().lower()
    k = kind.strip().lower()
    t = tag.strip().lower()
    results: list[StudySession] = []
    for s in sessions:
        if k and k != "all" and s.kind.strip().lower() != k:
            continue
        if t and not any(existing.strip().lower() == t for existing in s.tags):
            continue
        if q:
            haystack = " ".join(
                [s.session_id, s.topic, s.kind, *s.tags, *s.sources]
            ).lower()
            if q not in haystack:
                continue
        results.append(s)
    return results

def rename_session(
    session_id: str,
    new_topic: str,
    *,
    new_tags: list[str] | None = None,
    settings: Settings | None = None,
) -> StudySession:
    clean_topic = new_topic.strip()
    if not clean_topic:
        raise ValueError("Topic must not be empty.")
    sess = load_session(session_id, settings=settings)
    updated_tags = (
        [t.strip() for t in new_tags if str(t).strip()]
        if new_tags is not None
        else list(sess.tags)
    )
    updated = sess.model_copy(update={"topic": clean_topic, "tags": updated_tags})
    save_session(updated, settings=settings)
    return updated


def format_session_bundle_md(session: StudySession) -> str:
    lines = [
        f"# Study Session Bundle: {session.topic}",
        "",
        f"- **Session ID:** `{session.session_id}`",
        f"- **Kind:** {session.kind}",
        f"- **Created At:** {session.created_at}",
    ]
    if session.tags:
        lines.append(f"- **Tags:** {', '.join(session.tags)}")
    if session.sources:
        lines.append(f"- **Sources:** {', '.join(session.sources)}")
    lines.append("")

    if session.markdown_output.strip():
        lines.extend(["## Study Notes / Output", "", session.markdown_output.strip(), ""])

    if session.cards:
        lines.extend(["## Flashcards", ""])
        for idx, card in enumerate(session.cards, start=1):
            front = card.get("front", "")
            back = card.get("back", "")
            lines.append(f"{idx}. **Q:** {front} ? **A:** {back}")
        lines.append("")

    if session.questions:
        lines.extend(["## Practice Questions", ""])
        for idx, q in enumerate(session.questions, start=1):
            qtext = q.get("question", "")
            ans = q.get("model_answer", "")
            lines.append(f"{idx}. {qtext}")
            if ans:
                lines.append(f"   - *Model Answer:* {ans}")
        lines.append("")

    return "\n".join(lines).strip()

def export_all_sessions(
    output_dir: Path,
    *,
    query: str = "",
    kind: str = "all",
    tag: str = "",
    settings: Settings | None = None,
) -> list[Path]:
    """Export matching saved sessions as Markdown bundles into output_dir."""
    matches = filter_sessions(
        list_sessions(settings=settings),
        query=query,
        kind=kind,
        tag=tag,
    )
    if not matches:
        return []
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for session in matches:
        target = output_dir / f"{session.session_id}_bundle.md"
        target.write_text(format_session_bundle_md(session), encoding="utf-8")
        written.append(target)
    return written

def export_sessions_zip(
    zip_path: Path,
    *,
    query: str = "",
    kind: str = "all",
    tag: str = "",
    settings: Settings | None = None,
) -> list[str]:
    """Export matching saved sessions into a single ZIP archive; returns exported session IDs."""
    import zipfile

    matches = filter_sessions(
        list_sessions(settings=settings),
        query=query,
        kind=kind,
        tag=tag,
    )
    if not matches:
        return []
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    exported_ids: list[str] = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for session in matches:
            payload = json.dumps(session.model_dump(), indent=2)
            zf.writestr(f"{session.session_id}.json", payload.encode("utf-8"))
            exported_ids.append(session.session_id)
    return exported_ids


def import_sessions_zip(
    zip_path: Path,
    *,
    overwrite: bool = False,
    settings: Settings | None = None,
) -> list[str]:
    """Restore StudySession JSON records from a ZIP archive; returns imported session IDs."""
    import zipfile

    cfg = settings or get_settings()
    if not zip_path.exists():
        raise FileNotFoundError(f"Session archive not found: {zip_path}")

    imported_ids: list[str] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for name in sorted(zf.namelist()):
            if not name.endswith(".json"):
                continue
            raw_json = zf.read(name).decode("utf-8")
            session = StudySession.model_validate(json.loads(raw_json))
            target_file = cfg.sessions_dir / f"{session.session_id}.json"
            if target_file.exists() and not overwrite:
                continue
            save_session(session, settings=cfg)
            imported_ids.append(session.session_id)
    return imported_ids

def merge_sessions(
    session_ids: list[str],
    *,
    title: str,
    session_id: str | None = None,
    settings: Settings | None = None,
) -> StudySession:
    """Merge multiple saved StudySession records into one combined session."""
    if len(session_ids) < 2:
        raise ValueError("At least two session IDs are required to merge.")
    cleaned_title = title.strip()
    if not cleaned_title:
        raise ValueError("Merged session title cannot be empty.")

    cfg = settings or get_settings()
    sources = [load_session(sid, settings=cfg) for sid in session_ids]

    merged_tags: list[str] = []
    seen_tags: set[str] = set()
    sections: list[str] = [f"# {cleaned_title}", ""]

    for src in sources:
        for tag in src.tags:
            if tag not in seen_tags:
                seen_tags.add(tag)
                merged_tags.append(tag)
        sections.append(f"## {src.topic} (`{src.session_id}`)")
        sections.append("")
        sections.append((src.markdown_output or "").strip())
        sections.append("")

    merged_id = session_id or f"merged-{'-'.join(s.session_id for s in sources[:3])}"
    merged = StudySession(
        session_id=merged_id,
        topic=cleaned_title,
        kind="merged",
        tags=merged_tags,
        markdown_output="\n".join(sections).strip() + "\n",
    )
    save_session(merged, settings=cfg)
    return merged

def format_merged_session_filename(title: str) -> str:
    """Return a safe Markdown filename for a merged study session."""
    cleaned = ''.join(ch.lower() if ch.isalnum() else '-' for ch in (title or '').strip())
    while '--' in cleaned:
        cleaned = cleaned.replace('--', '-')
    slug = cleaned.strip('-') or 'merged-session'
    return f"{slug}.md"

def filter_sessions_by_kind(sessions: list, kind: str = "all") -> list:
    """Filter saved sessions by kind (case-insensitive); returns all when kind is all or blank."""
    normalized = (kind or "all").strip().lower()
    if not normalized or normalized == "all":
        return list(sessions)
    return [s for s in sessions if (getattr(s, "kind", "") or "").strip().lower() == normalized]
