import re

from playwright.sync_api import expect

BOX = "Your question"


def ask(page, text):
    page.get_by_role("textbox", name=BOX).fill(text)
    page.get_by_role("button", name="Ask", exact=True).click()


def no_sideways_scroll(page):
    return page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")


def test_answer_with_citation_and_source(base_url, open_page, problems):
    page = open_page(base_url)
    page.get_by_role("button", name="How do I fix a puncture?").click()
    expect(page.get_by_text("Cites its sources")).to_be_visible()
    cite = page.get_by_role("button", name=re.compile("Show source")).first
    cite.click()
    expect(page.locator(".source.open")).to_have_count(1)
    expect(page.locator(".source.open mark").first).to_be_visible()
    assert problems == []


def test_unknown_question_is_refused_with_closest_passages(base_url, open_page, problems):
    page = open_page(base_url)
    ask(page, "What is the capital of France?")
    expect(page.get_by_text("Not in your documents")).to_be_visible()
    expect(page.get_by_text("I could not find this in the documents.").first).to_be_visible()
    assert problems == []


def test_calculator_tool_and_conversation_reset(base_url, open_page):
    page = open_page(base_url)
    ask(page, "What is 12 * 7 + 6?")
    expect(page.get_by_text("90").first).to_be_visible()
    expect(page.get_by_text("Calculator")).to_be_visible()
    page.get_by_role("button", name="Clear the conversation").click()
    expect(page.get_by_role("heading", name="Ask your documents")).to_be_visible()


def test_search_can_be_limited_to_one_document(base_url, open_page):
    page = open_page(base_url)
    page.get_by_role("button", name="Tomato-Growing-Guide").click()
    ask(page, "What is the warranty?")
    expect(page.get_by_text("Not in your documents")).to_be_visible()


def test_enter_sends_and_conversation_survives_page_changes(base_url, open_page):
    page = open_page(base_url)
    box = page.get_by_role("textbox", name=BOX)
    box.fill("How many days of annual leave do I get?")
    box.press("Enter")
    expect(page.get_by_text("Cites its sources")).to_be_visible()
    page.get_by_role("link", name="Library").click()
    page.get_by_role("link", name="Ask").first.click()
    expect(page.get_by_text("Cites its sources")).to_be_visible()


def test_empty_library_asks_for_documents_then_upload_makes_it_answerable(empty_url, open_page, tmp_path, problems):
    page = open_page(empty_url)
    expect(page.get_by_role("link", name="Add documents first")).to_be_visible()
    expect(page.get_by_role("textbox", name=BOX)).to_be_disabled()
    page.get_by_role("link", name="Library").click()
    expect(page.get_by_text("No documents yet")).to_be_visible()
    note = tmp_path / "Pet-Rules.md"
    note.write_text("# Pet rules\n\nDogs are allowed in the office on Fridays. Cats are not allowed in the building.\n")
    page.get_by_test_id("file-input").set_input_files(str(note))
    expect(page.get_by_text("Added 1 document")).to_be_visible()
    page.get_by_test_id("file-input").set_input_files(str(note))
    expect(page.get_by_text("Already in the library")).to_be_visible()
    page.get_by_role("link", name="Ask").first.click()
    ask(page, "When are dogs allowed in the office?")
    expect(page.get_by_text("Cites its sources")).to_be_visible()
    expect(page.get_by_text("Friday").first).to_be_visible()
    assert problems == []


def test_unsupported_file_shows_a_clear_error(empty_url, open_page, tmp_path):
    page = open_page(empty_url)
    page.get_by_role("link", name="Library").click()
    bad = tmp_path / "picture.png"
    bad.write_bytes(b"\x89PNG not a document")
    page.get_by_test_id("file-input").set_input_files(str(bad))
    expect(page.locator(".bad-text, [role=alert]").first).to_be_visible()


def test_library_samples_passages_search_and_delete(empty_url, open_page, problems):
    page = open_page(empty_url)
    page.get_by_role("link", name="Library").click()
    page.get_by_role("button", name="Load sample documents").click()
    expect(page.locator(".doc")).to_have_count(6)
    page.get_by_role("button", name="Passages").first.click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.get_by_role("button", name="Close").click()
    page.get_by_role("textbox", name="Search the passages").fill("tyre pressure")
    page.keyboard.press("Enter")
    expect(page.locator(".hit, .result").first).to_be_visible()
    page.get_by_role("button", name=re.compile("^Delete ")).first.click()
    page.get_by_role("button", name="Really delete?").click()
    expect(page.locator(".doc")).to_have_count(5)
    page.get_by_role("button", name="Remove the samples").click()
    expect(page.get_by_text("No documents yet")).to_be_visible()
    assert problems == []


def test_quality_page_runs_the_checks(base_url, open_page, problems):
    page = open_page(base_url)
    page.get_by_role("link", name="Quality").click()
    page.get_by_role("button", name="Run the quality checks").click()
    expect(page.get_by_text("The quality gate passed.")).to_be_visible(timeout=60000)
    expect(page.get_by_role("img", name=re.compile("^Core questions passed"))).to_be_visible()
    page.get_by_role("tab", name=re.compile("^Hard")).click()
    expect(page.locator(".case").first).to_be_visible()
    assert problems == []


def test_theme_toggle_changes_and_persists(base_url, open_page):
    page = open_page(base_url, theme="light")
    before = page.evaluate("document.documentElement.dataset.theme")
    page.get_by_role("button", name="Toggle theme").click()
    after = page.evaluate("document.documentElement.dataset.theme")
    assert before != after
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == after


def test_unknown_address_falls_back_to_the_app(base_url, open_page):
    page = open_page(base_url + "/library")
    expect(page.get_by_role("heading", name="Library")).to_be_visible()


def test_phone_layout_has_no_sideways_scroll_and_keeps_the_composer_reachable(base_url, open_page, problems):
    page = open_page(base_url, mobile=True)
    assert no_sideways_scroll(page)
    page.get_by_role("button", name="How do I fix a puncture?").click()
    expect(page.get_by_text("Cites its sources")).to_be_visible()
    assert no_sideways_scroll(page)
    box = page.get_by_role("textbox", name=BOX).bounding_box()
    assert box is not None and 0 <= box["y"] < 844
    for path in ("Library", "Quality"):
        page.get_by_role("link", name=path).first.click()
        expect(page.get_by_role("heading", name=path)).to_be_visible()
        assert no_sideways_scroll(page)
    assert problems == []
