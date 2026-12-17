from __future__ import annotations

from pathlib import Path
import pymupdf


def export_markdown_to_pdf(markdown_text: str, output_path: str | Path) -> Path:
    """Render plain/Markdown study text into a multi-page PDF using PyMuPDF."""
    cleaned = markdown_text.strip()
    if not cleaned:
        raise ValueError("Cannot export empty study content to PDF.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open()
    try:
        margin = 48.0
        font_size = 10.5
        line_height = font_size * 1.35

        # Split into wrapped lines so pagination across PDF pages is predictable
        wrapped_lines: list[str] = []
        max_chars = 92
        for raw_line in cleaned.splitlines():
            line = raw_line.rstrip()
            if not line:
                wrapped_lines.append("")
                continue
            while len(line) > max_chars:
                split_at = line.rfind(" ", 0, max_chars)
                if split_at <= 0:
                    split_at = max_chars
                wrapped_lines.append(line[:split_at])
                line = line[split_at:].lstrip()
            wrapped_lines.append(line)

        page = doc.new_page()  # Letter size by default in PyMuPDF
        usable_height = page.rect.height - (2 * margin)
        lines_per_page = max(1, int(usable_height // line_height))

        for idx in range(0, len(wrapped_lines), lines_per_page):
            if idx > 0:
                page = doc.new_page()
            chunk = "\n".join(wrapped_lines[idx : idx + lines_per_page])
            rect = pymupdf.Rect(
                margin,
                margin,
                page.rect.width - margin,
                page.rect.height - margin,
            )
            page.insert_textbox(rect, chunk, fontsize=font_size, fontname="helv")

        doc.save(str(out))
    finally:
        doc.close()

    return out

def export_markdown_to_pdf_bytes(markdown_text: str) -> bytes:
    """Render plain/Markdown study text into PDF bytes in memory using PyMuPDF."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_pdf = Path(tmpdir) / "study_export.pdf"
        export_markdown_to_pdf(markdown_text, tmp_pdf)
        return tmp_pdf.read_bytes()
