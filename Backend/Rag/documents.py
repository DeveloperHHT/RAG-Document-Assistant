"""Reading documents (Markdown, text, PDF) and cutting them into chunks."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import PurePath
from typing import List, Optional

SUPPORTED_SUFFIXES = (".md", ".markdown", ".txt", ".pdf")


class DocumentError(ValueError):
    """The file cannot be read as a document."""


@dataclass(frozen=True)
class Page:
    number: int
    text: str


@dataclass(frozen=True)
class Chunk:
    ordinal: int
    page: int
    section: str
    text: str


def kind_of(name: str) -> str:
    suffix = PurePath(name).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise DocumentError(f"{name}: only {', '.join(SUPPORTED_SUFFIXES)} files are supported.")
    return "pdf" if suffix == ".pdf" else "markdown" if suffix in (".md", ".markdown") else "text"


def read_pages(name: str, data: bytes) -> List[Page]:
    """Text of every page. Markdown and text files count as one page."""
    kind = kind_of(name)
    if kind == "pdf":
        pages = _read_pdf(name, data)
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        pages = [Page(1, text)]
    pages = [Page(page.number, _clean(page.text)) for page in pages]
    if not any(page.text for page in pages):
        raise DocumentError(f"{name}: no text found" + (" (a scanned PDF needs OCR first)." if kind == "pdf" else "."))
    return pages


def _read_pdf(name: str, data: bytes) -> List[Page]:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError(f"{name}: the PDF is password protected.")
        return [Page(number, page.extract_text() or "") for number, page in enumerate(reader.pages, start=1)]
    except DocumentError:
        raise
    except (PyPdfError, ValueError, KeyError, OSError) as error:
        raise DocumentError(f"{name}: not a readable PDF ({error}).") from error


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+•]|\d{1,3}[.)])\s+")


@dataclass(frozen=True)
class _Unit:
    section: str
    text: str
    heading: bool = False


def _units(text: str) -> List[_Unit]:
    """Headings, list items and paragraphs, one unit each. Lines that only wrap inside a paragraph are joined."""
    units: List[_Unit] = []
    section = ""
    for block in re.split(r"\n\s*\n", text):
        body: List[str] = []  # lines of the unit being built

        def close() -> None:
            if body:
                units.append(_Unit(section, " ".join(body)))
                body.clear()

        for line in block.split("\n"):
            if not line.strip():
                continue
            heading = _HEADING.match(line)
            if heading:
                close()
                section = heading.group(1)
                units.append(_Unit(section, section, heading=True))
            elif _LIST_ITEM.match(line):
                close()
                body.append(line.strip())
            else:
                body.append(line.strip())
        close()
    return units


def chunk_pages(pages: List[Page], size: int = 110, overlap: int = 25) -> List[Chunk]:
    """Cuts pages into chunks of at most `size` words. A chunk is a few whole lines (paragraphs, list items, sentences).

    Neighbouring chunks share up to `overlap` words (whole lines at the end) so an answer on a boundary is still found whole.
    A Markdown heading is stored with every chunk below it and shown in the citation; a new heading starts a new chunk.
    """
    if size < 10 or not 0 <= overlap < size:
        raise ValueError("size must be at least 10 and overlap must be smaller than size")
    chunks: List[Chunk] = []
    for page in pages:
        chunks.extend(_pack(_units(page.text), page.number, size, overlap, len(chunks)))
    return chunks


def _words(lines: List[str]) -> int:
    return sum(len(line.split()) for line in lines)


def _pack(units: List[_Unit], page: int, size: int, overlap: int, start: int) -> List[Chunk]:
    out: List[Chunk] = []
    current: List[str] = []
    fresh = 0  # words that are not borrowed from the previous chunk
    section: Optional[str] = None
    pending: List[str] = []  # a heading waits here and joins the line below it

    def emit() -> None:
        out.append(Chunk(start + len(out), page, section or "", "\n".join(current)))

    for unit in units:
        if section is not None and unit.section != section and fresh > 0:
            emit()  # a new section starts a new chunk, without borrowed lines
            current, fresh = [], 0
        section = unit.section
        if unit.heading:
            pending.append(unit.text)
            continue
        for piece in pending + _split_long(unit.text, size - overlap):
            n = len(piece.split())
            if current and _words(current) + n > size and fresh > 0:
                emit()
                current = _tail(current, overlap)
                fresh = 0
            current.append(piece)
            fresh += n
        pending = []
    for piece in pending:
        current.append(piece)
        fresh += len(piece.split())
    if fresh > 0:
        emit()
    return out


def _tail(lines: List[str], overlap: int) -> List[str]:
    """The last whole lines that together stay within `overlap` words."""
    kept: List[str] = []
    total = 0
    for line in reversed(lines):
        n = len(line.split())
        if total + n > overlap:
            break
        kept.insert(0, line)
        total += n
    return kept


def _split_long(text: str, size: int) -> List[str]:
    """A line longer than `size` words is split at sentence ends (or at word counts when it has none)."""
    if len(text.split()) <= size:
        return [text]
    from .text import sentences

    pieces: List[str] = []
    buffer: List[str] = []
    for sentence in sentences(text):
        parts = sentence.split()
        while len(parts) > size:
            if buffer:
                pieces.append(" ".join(buffer))
                buffer = []
            pieces.append(" ".join(parts[:size]))
            parts = parts[size:]
        if len(buffer) + len(parts) > size and buffer:
            pieces.append(" ".join(buffer))
            buffer = []
        buffer.extend(parts)
    if buffer:
        pieces.append(" ".join(buffer))
    return pieces
