from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Literal
import pymupdf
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
            parts.append(f"[{chunk.source_name} | {loc}]\n{chunk.text}")
        return "\n\n".join(parts)


def parse_page_range(spec: str | Iterable[int] | None, page_count: int | None = None) -> list[int] | None:
    """Parse a 1-based page specification like '1-3, 5, 8-10' into a sorted list of unique page numbers."""
    if spec is None:
        return None

    selected: set[int] = set()
    if isinstance(spec, str):
        cleaned = spec.strip()
        if not cleaned:
            return None
        for raw_part in cleaned.split(","):
            part = raw_part.strip()
            if not part:
                raise ValueError(f"Invalid empty segment in page range: '{spec}'")
            if "-" in part:
                bounds = [b.strip() for b in part.split("-")]
                if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                    raise ValueError(f"Invalid page range segment: '{part}'")
                start_page = int(bounds[0])
                end_page = int(bounds[1])
                if start_page < 1 or end_page < 1:
                    raise ValueError("Page numbers must be >= 1.")
                if start_page > end_page:
                    raise ValueError(f"Invalid reversed page range: '{part}'")
                for p in range(start_page, end_page + 1):
                    selected.add(p)
            else:
                if not part.isdigit():
                    raise ValueError(f"Invalid page number: '{part}'")
                page_num = int(part)
                if page_num < 1:
                    raise ValueError("Page numbers must be >= 1.")
                selected.add(page_num)
    else:
        for p in spec:
            if isinstance(p, bool) or not isinstance(p, int) or p < 1:
                raise ValueError(f"Invalid page number: {p!r}")
            selected.add(p)

    if not selected:
        raise ValueError("No valid pages selected.")

    if page_count is not None:
        out_of_bounds = sorted(p for p in selected if p > page_count)
        if out_of_bounds:
            raise ValueError(
                f"Requested page(s) {out_of_bounds} exceed total pages ({page_count})."
            )

    return sorted(selected)


def parse_syllabus_topics(topics: str | Iterable[str] | None) -> list[str]:
    """Normalize syllabus topics from a delimited string or iterable into clean non-empty terms."""
    if topics is None:
        return []
    raw_items = (
        topics.replace("\n", ",").replace(";", ",").split(",")
        if isinstance(topics, str)
        else list(topics)
    )
    normalized: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        term = " ".join(str(item).split()).strip()
        key = term.lower()
        if term and key not in seen:
            seen.add(key)
            normalized.append(term)
    return normalized


def scope_document_topics(doc: LoadedDocument, topics: str | Iterable[str] | None) -> LoadedDocument:
    """Filter a LoadedDocument's chunks to those matching any given syllabus topic."""
    terms = parse_syllabus_topics(topics)
    if not terms:
        return doc

    lowered_terms = [t.lower() for t in terms]
    matched: list[DocumentChunk] = []
    for chunk in doc.chunks:
        haystack = f"{chunk.section_title}\n{chunk.text}".lower()
        if any(term in haystack for term in lowered_terms):
            matched.append(
                chunk.model_copy(update={"chunk_id": len(matched) + 1})
            )

    if not matched:
        raise ValueError(
            f"No content in '{doc.source_name}' matched syllabus topics: {', '.join(terms)}"
        )

    return doc.model_copy(update={"chunks": matched})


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


def _load_pdf(path: Path, pages: str | Iterable[int] | None = None) -> LoadedDocument:
    doc = pymupdf.open(path)
    try:
        total_pages = len(doc)
        selected_pages = parse_page_range(pages, page_count=total_pages)
        page_numbers = selected_pages if selected_pages is not None else list(range(1, total_pages + 1))

        chunks: list[DocumentChunk] = []
        next_id = 1
        for page_num in page_numbers:
            page_index = page_num - 1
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
            scope_note = f" on pages {page_numbers}" if selected_pages is not None else ""
            raise ValueError(f"No extractable text found in PDF: {path.name}{scope_note}")

        return LoadedDocument(
            source_path=path.resolve(),
            source_name=path.name,
            file_type="pdf",
            page_count=total_pages,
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


def load_document(
    file_path: str | Path,
    pages: str | Iterable[int] | None = None,
    syllabus_topics: str | Iterable[str] | None = None,
) -> LoadedDocument:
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
        loaded = _load_pdf(path, pages=pages)
    else:
        if pages is not None:
            parse_page_range(pages)
        if ext in {".md", ".markdown"}:
            loaded = _load_markdown_or_text(path, "md")
        else:
            loaded = _load_markdown_or_text(path, "txt")

    return scope_document_topics(loaded, syllabus_topics)


def load_documents(
    file_paths: Iterable[str | Path],
    pages: str | Iterable[int] | None = None,
    syllabus_topics: str | Iterable[str] | None = None,
) -> LoadedDocument:
    """Load and merge one or more documents into a single source-attributed LoadedDocument."""
    paths = [Path(p) for p in file_paths]
    if not paths:
        raise ValueError("At least one document path is required.")

    loaded_docs = [
        load_document(p, pages=pages, syllabus_topics=syllabus_topics) for p in paths
    ]
    if len(loaded_docs) == 1:
        return loaded_docs[0]

    merged_chunks: list[DocumentChunk] = []
    total_pages = 0
    has_pdf_pages = False
    for doc in loaded_docs:
        if doc.page_count is not None:
            total_pages += doc.page_count
            has_pdf_pages = True
        for chunk in doc.chunks:
            merged_chunks.append(
                chunk.model_copy(update={"chunk_id": len(merged_chunks) + 1})
            )

    file_types = {d.file_type for d in loaded_docs}
    merged_type: Literal["pdf", "md", "txt"] = (
        next(iter(file_types)) if len(file_types) == 1 else "pdf"
    )

    return LoadedDocument(
        source_path=loaded_docs[0].source_path,
        source_name=", ".join(d.source_name for d in loaded_docs),
        file_type=merged_type,
        page_count=total_pages if has_pdf_pages else None,
        chunks=merged_chunks,
    )
