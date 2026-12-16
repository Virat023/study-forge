from __future__ import annotations

from pathlib import Path
from typing import Literal
import fitz
from pydantic import BaseModel, Field


SUPPORTED_EXTENSIONS = {".pdf", ".md", ".markdown", ".txt"}


class DocumentChunk(BaseModel):
    chunk_id: int = Field(ge=1)
    source_name: str
    file_type: Literal["pdf", "md", "txt"]
    page_number: int | None = Field(default=None, ge=1)
    section_title: str = "General"
    text: str


class LoadedDocument(BaseModel):
    source_path: Path
    source_name: str
    file_type: Literal["pdf", "md", "txt"]
    page_count: int | None = None
    chunks: list[DocumentChunk] = Field(default_factory=list)

    @property
    def full_text(self) -> str:
        parts: list[str] = []
        for chunk in self.chunks:
            loc = f"Page {chunk.page_number}" if chunk.page_number is not None else chunk.section_title
            parts.append(f"[{self.source_name} | {loc}]\n{chunk.text}")
        return "\n\n".join(parts)


def _split_paragraphs(text: str, max_chars: int = 1400) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        single = " ".join(text.split()).strip()
        return [single] if single else []

    groups: list[str] = []
    current: list[str] = []
    current_len = 0

    for para in paragraphs:
        normalized = " ".join(para.split())
        if len(normalized) > max_chars:
            if current:
                groups.append("\n".join(current))
                current = []
                current_len = 0
            for start in range(0, len(normalized), max_chars):
                groups.append(normalized[start : start + max_chars].strip())
            continue

        projected = current_len + len(normalized) + (1 if current else 0)
        if projected > max_chars and current:
            groups.append("\n".join(current))
            current = [normalized]
            current_len = len(normalized)
        else:
            current.append(normalized)
            current_len = projected

    if current:
        groups.append("\n".join(current))
    return groups


def _load_pdf(path: Path) -> LoadedDocument:
    doc = fitz.open(path)
    try:
        chunks: list[DocumentChunk] = []
        next_id = 1
        for page_index in range(len(doc)):
            page_num = page_index + 1
            raw_text = doc[page_index].get_text("text") or ""
            for block in _split_paragraphs(raw_text):
                first_line = block.splitlines()[0].strip() if block.splitlines() else ""
                section = first_line[:80] if 0 < len(first_line) <= 80 else f"Page {page_num}"
                chunks.append(
                    DocumentChunk(
                        chunk_id=next_id,
                        source_name=path.name,
                        file_type="pdf",
                        page_number=page_num,
                        section_title=section,
                        text=block,
                    )
                )
                next_id += 1

        if not chunks:
            raise ValueError(f"No extractable text found in PDF: {path.name}")

        return LoadedDocument(
            source_path=path.resolve(),
            source_name=path.name,
            file_type="pdf",
            page_count=len(doc),
            chunks=chunks,
        )
    finally:
        doc.close()


def _load_markdown_or_text(path: Path, file_type: Literal["md", "txt"]) -> LoadedDocument:
    raw_text = path.read_text(encoding="utf-8")
    current_section = path.stem.replace("_", " ").replace("-", " ").title()
    chunks: list[DocumentChunk] = []
    next_id = 1

    if file_type == "md":
        sections: list[tuple[str, list[str]]] = []
        active_title = current_section
        active_lines: list[str] = []

        for line in raw_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                if active_lines:
                    sections.append((active_title, active_lines))
                    active_lines = []
                heading = stripped.lstrip("#").strip()
                active_title = heading or active_title
            else:
                active_lines.append(line)

        if active_lines:
            sections.append((active_title, active_lines))

        for sec_title, sec_lines in sections:
            sec_text = "\n".join(sec_lines)
            for block in _split_paragraphs(sec_text):
                chunks.append(
                    DocumentChunk(
                        chunk_id=next_id,
                        source_name=path.name,
                        file_type="md",
                        page_number=None,
                        section_title=sec_title,
                        text=block,
                    )
                )
                next_id += 1
    else:
        for block in _split_paragraphs(raw_text):
            chunks.append(
                DocumentChunk(
                    chunk_id=next_id,
                    source_name=path.name,
                    file_type="txt",
                    page_number=None,
                    section_title=current_section,
                    text=block,
                )
            )
            next_id += 1

    if not chunks:
        raise ValueError(f"Document is empty or contains no readable text: {path.name}")

    return LoadedDocument(
        source_path=path.resolve(),
        source_name=path.name,
        file_type=file_type,
        page_count=None,
        chunks=chunks,
    )


def load_document(file_path: str | Path) -> LoadedDocument:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")
    if not path.is_file():
        raise ValueError(f"Expected a file path, got directory: {path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext}'. Supported types: PDF, Markdown (.md), TXT (.txt)."
        )

    if ext == ".pdf":
        return _load_pdf(path)
    if ext in {".md", ".markdown"}:
        return _load_markdown_or_text(path, "md")
    return _load_markdown_or_text(path, "txt")
