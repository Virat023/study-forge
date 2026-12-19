from __future__ import annotations

def render_merged_session_pdf_bytes(title: str, markdown_text: str) -> bytes:
    """Render merged session Markdown into PDF bytes via PyMuPDF."""
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    body = f"{title.strip()}\n\n{(markdown_text or '').strip()}"[:4000]
    page.insert_text((72, 72), body)
    data = doc.tobytes()
    doc.close()
    return data
