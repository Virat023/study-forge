from __future__ import annotations

def render_merged_session_pdf_bytes(title: str, markdown_text: str) -> bytes:
    """Render a merged session into PDF bytes via export_markdown_to_pdf."""
    import tempfile
    from pathlib import Path
    from study_forge.generator.pdf_export import export_markdown_to_pdf

    clean_title = (title or "").strip() or "Combined Revision Pack"
    clean_body = (markdown_text or "").strip() or "_No merged content available._"
    body = f"# {clean_title}\n\n{clean_body}"
    with tempfile.TemporaryDirectory() as tmp:
        saved_pdf = export_markdown_to_pdf(body, Path(tmp) / "merged_pack.pdf")
        return Path(saved_pdf).read_bytes()
