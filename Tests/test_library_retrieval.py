from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from Backend.Rag.config import Config
from Backend.Rag.documents import DocumentError
from Backend.Rag.embeddings import HashingEmbedder
from Backend.Rag.library import Library, LibraryError


def test_embeddings_are_normalised_and_stable():
    embedder = HashingEmbedder(256)
    a = embedder.embed(["descale the coffee machine", "descaling the machine", "tomato seeds", ""])
    assert np.allclose(np.linalg.norm(a[:3], axis=1), 1.0, atol=1e-5)
    assert float(a[3].sum()) == 0.0  # empty text gives the zero vector, not NaN
    assert np.array_equal(a, HashingEmbedder(256).embed(["descale the coffee machine", "descaling the machine", "tomato seeds", ""]))
    assert float(a[0] @ a[1]) > float(a[0] @ a[2]) + 0.2
    with pytest.raises(ValueError):
        HashingEmbedder(8)


def test_samples_are_indexed(runtime):
    documents = runtime.library.documents()
    assert len(documents) == 6 and all(d.sample and d.chunks > 0 for d in documents)
    assert len(runtime.library.index) == sum(d.chunks for d in documents)


@pytest.mark.parametrize("question,document", [
    ("How often should I descale the machine?", "Nimbus-Barista-300-Manual.md"),
    ("How many days of annual leave do I get?", "Northwind-Leave-Policy.md"),
    ("What encryption does Stashly use?", "Stashly-Backup-FAQ.md"),
    ("How do I fix a puncture?", "Trailhead-Bike-Maintenance.md"),
])
def test_search_finds_the_right_document_first(runtime, question, document):
    assert runtime.library.search(question, 3)[0].chunk.document == document


def test_search_can_be_limited_to_documents(runtime):
    tomato = next(d.id for d in runtime.library.documents() if d.name.startswith("Tomato"))
    hits = runtime.library.search("How often should I descale the machine?", 4, {tomato})
    assert hits and all(hit.chunk.document_id == tomato for hit in hits)


def test_unknown_words_lower_the_support(runtime):
    known = runtime.library.search("When is Stashly support available?", 1)[0]
    unknown = runtime.library.search("Which battery does the Nimbus Barista use?", 1)[0]
    assert known.support > 0.6 and unknown.support < 0.5


def test_same_content_is_stored_once(empty_runtime):
    library = empty_runtime.library
    first = library.add("a.md", b"# A\n\nSome text about bees and honey.")
    second = library.add("copy.md", b"# A\n\nSome text about bees and honey.")
    assert not first.duplicate and second.duplicate and second.document.id == first.document.id
    assert len(library.documents()) == 1


def test_add_rejects_bad_files(empty_runtime):
    library = empty_runtime.library
    with pytest.raises(DocumentError, match="empty"):
        library.add("a.md", b"")
    with pytest.raises(DocumentError, match="supported"):
        library.add("a.exe", b"x")
    big = Library(replace(empty_runtime.config, max_upload_bytes=10), empty_runtime.library.embedder, Path(":memory:"))
    with pytest.raises(DocumentError, match="larger"):
        big.add("a.md", b"x" * 11)
    small = Library(replace(empty_runtime.config, max_documents=1), empty_runtime.library.embedder, Path(":memory:"))
    small.add("a.md", b"first document text")
    with pytest.raises(LibraryError, match="full"):
        small.add("b.md", b"second document text")


def test_remove_and_clear(runtime):
    library = runtime.library
    first = library.documents()[0]
    library.remove(first.id)
    assert first.id not in {d.id for d in library.documents()} and all(c.document_id != first.id for c in library.index.chunks)
    with pytest.raises(LibraryError):
        library.remove(first.id)
    library.add("mine.md", b"My own notes about gardens and tools.")
    assert library.clear(only_samples=True) == 5
    assert [d.name for d in library.documents()] == ["mine.md"]


def test_library_survives_a_restart(config):
    from Backend.Rag.runtime import build_runtime

    first = build_runtime(config)
    first.load_samples()
    first.library.close()
    again = build_runtime(config)
    assert len(again.library.documents()) == 6
    assert again.library.search("How many weeks of parental leave are there?", 1)[0].chunk.document == "Northwind-Leave-Policy.md"
    again.library.close()


def test_a_different_embedder_starts_a_clean_library(config):
    from Backend.Rag.runtime import build_runtime

    first = build_runtime(config)
    first.load_samples()
    first.library.close()
    other = Library(config, HashingEmbedder(512))  # other vector size: old vectors cannot be compared
    assert other.documents() == []
    other.close()
