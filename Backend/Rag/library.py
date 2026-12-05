"""The library: documents and their chunks in SQLite, with the search index kept in memory.

SQLite is in the Python standard library, so nothing extra is installed, and one file holds everything.
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set

import numpy as np

from .config import Config
from .documents import DocumentError, chunk_pages, kind_of, read_pages
from .embeddings import Embedder
from .index import Hit, SearchIndex, StoredChunk

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    pages INTEGER NOT NULL,
    words INTEGER NOT NULL,
    size_bytes INTEGER NOT NULL,
    added_at REAL NOT NULL,
    sample INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    page INTEGER NOT NULL,
    section TEXT NOT NULL,
    text TEXT NOT NULL,
    vector BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_by_document ON chunks(document_id);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class LibraryError(ValueError):
    """The request cannot be done (too many documents, unknown id, ...)."""


@dataclass(frozen=True)
class DocumentInfo:
    id: int
    name: str
    kind: str
    pages: int
    words: int
    chunks: int
    size_bytes: int
    added_at: float
    sample: bool

    def as_dict(self) -> Dict[str, object]:
        return self.__dict__.copy()


class Library:
    def __init__(self, config: Config, embedder: Embedder, path: Optional[Path] = None) -> None:
        self.config = config
        self.embedder = embedder
        self._lock = threading.RLock()
        location = path if path is not None else config.database_path
        if str(location) != ":memory:":
            Path(location).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(location), check_same_thread=False)
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)
        self._check_embedder()
        self._index = self._load_index()

    # ------------------------------------------------------------------ reading

    @property
    def index(self) -> SearchIndex:
        return self._index

    def documents(self) -> List[DocumentInfo]:
        with self._lock:
            rows = self._db.execute(
                "SELECT d.id, d.name, d.kind, d.pages, d.words, COUNT(c.id), d.size_bytes, d.added_at, d.sample "
                "FROM documents d LEFT JOIN chunks c ON c.document_id = d.id GROUP BY d.id ORDER BY d.id"
            ).fetchall()
        return [DocumentInfo(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], bool(r[8])) for r in rows]

    def document(self, document_id: int) -> DocumentInfo:
        for info in self.documents():
            if info.id == document_id:
                return info
        raise LibraryError(f"No document with id {document_id}.")

    def chunks_of(self, document_id: int) -> List[StoredChunk]:
        self.document(document_id)
        return [chunk for chunk in self._index.chunks if chunk.document_id == document_id]

    def search(self, query: str, k: Optional[int] = None, document_ids: Optional[Set[int]] = None) -> List[Hit]:
        vector = self.embedder.embed([query])[0]
        return self._index.search(query, vector, k or self.config.top_k, document_ids)

    # ------------------------------------------------------------------ changing

    def add(self, name: str, data: bytes, sample: bool = False) -> "AddResult":
        """Adds a document. The same content added twice is recognised and not stored again."""
        name = Path(name).name or "document"
        kind_of(name)
        if not data:
            raise DocumentError(f"{name}: the file is empty.")
        if len(data) > self.config.max_upload_bytes:
            raise DocumentError(f"{name}: larger than {self.config.max_upload_bytes // (1024 * 1024)} MB.")
        digest = hashlib.sha256(data).hexdigest()
        with self._lock:
            row = self._db.execute("SELECT id FROM documents WHERE sha256 = ?", (digest,)).fetchone()
            if row:
                return AddResult(self.document(row[0]), duplicate=True)
            if len(self.documents()) >= self.config.max_documents:
                raise LibraryError(f"The library is full ({self.config.max_documents} documents).")
            pages = read_pages(name, data)
            chunks = chunk_pages(pages, self.config.chunk_words, self.config.chunk_overlap)
            vectors = self.embedder.embed([f"{chunk.section} {chunk.text}" if chunk.section else chunk.text for chunk in chunks])
            word_count = sum(len(page.text.split()) for page in pages)
            with self._db:
                cursor = self._db.execute(
                    "INSERT INTO documents (name, kind, sha256, pages, words, size_bytes, added_at, sample) VALUES (?,?,?,?,?,?,?,?)",
                    (name, kind_of(name), digest, len(pages), word_count, len(data), time.time(), int(sample)),
                )
                document_id = cursor.lastrowid
                self._db.executemany(
                    "INSERT INTO chunks (document_id, ordinal, page, section, text, vector) VALUES (?,?,?,?,?,?)",
                    [(document_id, c.ordinal, c.page, c.section, c.text, vectors[i].tobytes()) for i, c in enumerate(chunks)],
                )
            self._index = self._load_index()
            return AddResult(self.document(document_id), duplicate=False)

    def remove(self, document_id: int) -> None:
        with self._lock:
            self.document(document_id)
            with self._db:
                self._db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            self._index = self._load_index()

    def clear(self, only_samples: bool = False) -> int:
        with self._lock:
            ids = [info.id for info in self.documents() if info.sample or not only_samples]
            with self._db:
                self._db.executemany("DELETE FROM documents WHERE id = ?", [(i,) for i in ids])
            self._index = self._load_index()
            return len(ids)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    # ------------------------------------------------------------------ internals

    def _check_embedder(self) -> None:
        """Vectors made by another embedder or size cannot be compared: drop them and start empty."""
        stamp = f"{self.embedder.name}:{self.embedder.dim}"
        row = self._db.execute("SELECT value FROM meta WHERE key = 'embedder'").fetchone()
        with self._db:
            if row and row[0] != stamp:
                self._db.execute("DELETE FROM documents")
            self._db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('embedder', ?)", (stamp,))

    def _load_index(self) -> SearchIndex:
        rows = self._db.execute(
            "SELECT c.id, c.document_id, d.name, c.ordinal, c.page, c.section, c.text, c.vector "
            "FROM chunks c JOIN documents d ON d.id = c.document_id ORDER BY c.document_id, c.ordinal"
        ).fetchall()
        chunks = [StoredChunk(r[0], r[1], r[2], r[3], r[4], r[5], r[6]) for r in rows]
        vectors = (
            np.vstack([np.frombuffer(r[7], dtype=np.float32) for r in rows])
            if rows
            else np.zeros((0, self.embedder.dim), dtype=np.float32)
        )
        return SearchIndex(chunks, vectors)


@dataclass(frozen=True)
class AddResult:
    document: DocumentInfo
    duplicate: bool
