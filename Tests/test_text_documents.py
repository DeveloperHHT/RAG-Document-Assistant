import pytest

from Backend.Rag.documents import DocumentError, Page, chunk_pages, kind_of, read_pages
from Backend.Rag.text import content_terms, sentences, stem

from .conftest import make_pdf


def test_stem_joins_word_forms():
    assert stem("descaling") == stem("descale") == stem("descaled")
    assert stem("filters") == stem("filter")
    assert stem("encryption") == stem("encrypted")
    assert stem("is") == "is" and stem("42") == "42"


def test_content_terms_drop_stopwords_and_question_words():
    assert content_terms("How often should I descale the machine?") == ["descal", "machin"]


def test_sentences_keep_list_numbers_attached():
    assert sentences("1. Take the wheel out. It is easy.\n2. Lever the tyre off.") == [
        "1. Take the wheel out.", "It is easy.", "2. Lever the tyre off."]


def test_kind_of_rejects_unknown_types():
    assert kind_of("a.MD") == "markdown" and kind_of("a.pdf") == "pdf" and kind_of("a.txt") == "text"
    with pytest.raises(DocumentError):
        kind_of("photo.png")


def test_read_text_falls_back_to_latin1_and_rejects_empty():
    assert read_pages("a.txt", "caf\xe9".encode("latin-1"))[0].text == "caf\xe9"
    with pytest.raises(DocumentError):
        read_pages("a.txt", b"  \n \n")


def test_read_pdf_pages_and_errors():
    pages = read_pages("book.pdf", make_pdf(["First page text", "Second page text"]))
    assert [p.number for p in pages] == [1, 2] and "Second" in pages[1].text
    with pytest.raises(DocumentError, match="not a readable PDF"):
        read_pages("broken.pdf", b"%PDF-1.4 this is not a pdf")


def test_chunks_respect_size_and_keep_headings():
    text = "# Title\n\nIntro here.\n\n## Care\n\n- first item\n- second item\n\n" + " ".join(f"Word{i}." for i in range(300))
    chunks = chunk_pages([Page(1, text)], size=60, overlap=15)
    assert all(len(c.text.split()) <= 60 for c in chunks)
    assert chunks[0].section == "Title" and chunks[1].section == "Care"
    assert chunks[1].text.startswith("Care\n- first item\n- second item")
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))


def test_chunk_overlap_repeats_whole_lines():
    text = "\n\n".join(f"- line number {i} has some words" for i in range(30))
    chunks = chunk_pages([Page(1, text)], size=30, overlap=12)
    assert len(chunks) > 2
    last_line = chunks[0].text.split("\n")[-1]
    assert last_line in chunks[1].text.split("\n")


def test_chunk_arguments_are_checked():
    with pytest.raises(ValueError):
        chunk_pages([Page(1, "x")], size=5, overlap=1)
    with pytest.raises(ValueError):
        chunk_pages([Page(1, "x")], size=50, overlap=50)
