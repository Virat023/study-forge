from __future__ import annotations
from pathlib import Path

def build_merged_pdf_filename(title: str) -> str:
    """Return a deterministic, filesystem-safe PDF filename for a merged pack."""
    import re

    clean = (title or "").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", clean).strip("-")[:64].rstrip("-")
    return f"{slug or 'combined-revision-pack'}.pdf"


def render_merged_session_pdf_bytes(title: str, markdown_text: str) -> bytes:
    """Render a merged session into PDF bytes via export_markdown_to_pdf."""
    import tempfile
    from pathlib import Path
    from study_forge.generator.pdf_export import export_markdown_to_pdf

    clean_title = (title or "").strip() or "Combined Revision Pack"
    clean_body = (markdown_text or "").strip() or "_No merged content available._"
    body = f"# {clean_title}\n\n{clean_body}"
    filename = build_merged_pdf_filename(clean_title)
    with tempfile.TemporaryDirectory() as tmp:
        saved_pdf = export_markdown_to_pdf(body, Path(tmp) / filename)
        return Path(saved_pdf).read_bytes()

def resolve_safe_export_path(base_dir: Path, filename: str) -> Path:
    """Resolve a PDF export path strictly inside base_dir without traversal."""
    base = Path(base_dir).resolve()
    normalized = filename.replace("\\", "/").strip()
    name = normalized.split("/")[-1].strip()
    if not name or name in {".", ".."}:
        raise ValueError(f"Invalid export filename: {filename!r}")
    if not name.lower().endswith(".pdf"):
        name = f"{name}.pdf"
    target = (base / name).resolve()
    if base not in target.parents:
        raise ValueError(f"Export path escapes base directory: {filename!r}")
    return target

def prepare_export_destination(base_dir: Path, topic_label: str) -> Path:
    """Create base_dir and return a safe .pdf export path for topic_label."""
    dest_dir = Path(base_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = build_merged_pdf_filename(topic_label)
    return resolve_safe_export_path(dest_dir, filename)

