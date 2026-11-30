"""Document validation, text extraction (PDF/Markdown/TXT), and recursive chunking."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from app.core.config import settings
from app.core.exceptions import ValidationError

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".txt": "text/plain",
}

ALLOWED_MIME_TYPES = {"application/pdf", "text/markdown", "text/plain", "application/octet-stream"}

_MULTI_NEWLINE = re.compile(r"\n{3,}")
_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


@dataclass
class ExtractedSegment:
    text: str
    page: int | None = None
    section: str = ""
    source_type: str = "txt"


@dataclass
class TextChunk:
    chunk_index: int
    content: str
    metadata: dict


def validate_upload(filename: str, content_type: str | None, data: bytes) -> str:
    """Validate file extension, MIME type, size limit, and basic file signature."""
    if not data:
        raise ValidationError("Uploaded file is empty")
    if len(data) > settings.max_upload_bytes:
        raise ValidationError(f"File exceeds maximum allowed size ({settings.max_upload_bytes} bytes)")
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Unsupported file type; allowed formats are PDF, Markdown, and TXT")
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        raise ValidationError(f"Unsupported MIME type: {mime}")
    canonical_mime = ALLOWED_EXTENSIONS[ext]
    if canonical_mime == "application/pdf" and not data.lstrip().startswith(b"%PDF-"):
        raise ValidationError("File extension is .pdf but content does not have a valid PDF header")
    if canonical_mime in ("text/markdown", "text/plain"):
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError("Text/Markdown files must be valid UTF-8") from exc
    return canonical_mime


def normalize_text(text: str) -> str:
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    cleaned = "\n".join(line.rstrip() for line in cleaned.split("\n"))
    return _MULTI_NEWLINE.sub("\n\n", cleaned).strip()


def extract_segments(filename: str, mime_type: str, data: bytes) -> list[ExtractedSegment]:
    ext = Path(filename).suffix.lower()
    if mime_type == "application/pdf" or ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        segments: list[ExtractedSegment] = []
        for idx, page in enumerate(reader.pages, start=1):
            raw = normalize_text(page.extract_text() or "")
            if raw:
                segments.append(ExtractedSegment(text=raw, page=idx, section=f"Page {idx}", source_type="pdf"))
        return segments

    text = normalize_text(data.decode("utf-8", errors="replace"))
    if not text:
        return []

    if mime_type == "text/markdown" or ext in (".md", ".markdown"):
        matches = list(_MD_HEADING.finditer(text))
        if not matches:
            return [ExtractedSegment(text=text, source_type="markdown")]
        segments = []
        if matches[0].start() > 0:
            intro = text[: matches[0].start()].strip()
            if intro:
                segments.append(ExtractedSegment(text=intro, section="Introduction", source_type="markdown"))
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            section_title = match.group(2).strip()
            body = text[match.start() : end].strip()
            if body:
                segments.append(ExtractedSegment(text=body, section=section_title, source_type="markdown"))
        return segments

    return [ExtractedSegment(text=text, source_type="txt")]


def _split_recursive(text: str, chunk_size: int, chunk_overlap: int, separators: tuple[str, ...]) -> list[str]:
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []
    if not separators:
        step = max(1, chunk_size - chunk_overlap)
        return [text[i : i + chunk_size].strip() for i in range(0, len(text), step) if text[i : i + chunk_size].strip()]

    sep = separators[0]
    parts = text.split(sep) if sep else list(text)
    if len(parts) == 1:
        return _split_recursive(text, chunk_size, chunk_overlap, separators[1:])

    chunks: list[str] = []
    current = ""
    for part in parts:
        piece = part.strip()
        if not piece:
            continue
        candidate = f"{current}{sep}{piece}" if current else piece
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            if len(piece) > chunk_size:
                chunks.extend(_split_recursive(piece, chunk_size, chunk_overlap, separators[1:]))
                current = ""
            else:
                if chunk_overlap > 0 and chunks:
                    tail = chunks[-1][-chunk_overlap:].strip()
                    current = f"{tail}{sep}{piece}".strip() if tail and len(f"{tail}{sep}{piece}") <= chunk_size else piece
                else:
                    current = piece
    if current:
        chunks.append(current)
    return chunks


def chunk_segments(
    segments: list[ExtractedSegment],
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    embedding_model: str | None = None,
) -> list[TextChunk]:
    size = chunk_size or settings.chunk_size
    overlap = chunk_overlap if chunk_overlap is not None else settings.chunk_overlap
    model = embedding_model or settings.embedding_model
    out: list[TextChunk] = []
    idx = 0
    for seg in segments:
        pieces = _split_recursive(seg.text, size, overlap, ("\n\n", "\n", ". ", " "))
        for piece in pieces:
            meta: dict = {
                "source_type": seg.source_type,
                "chunk_index": idx,
                "embedding_model": model,
            }
            if seg.page is not None:
                meta["page"] = seg.page
            if seg.section:
                meta["section"] = seg.section
            out.append(TextChunk(chunk_index=idx, content=piece, metadata=meta))
            idx += 1
    return out
