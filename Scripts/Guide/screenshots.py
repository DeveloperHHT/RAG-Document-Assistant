"""Takes the screenshots for the user guide from a real server that has its own temporary library.

Nothing in the project is changed: the library lives in memory, and the file that is uploaded for the pictures is
created in a temporary folder, so no personal folder names end up on screen.
"""
from __future__ import annotations

import socket
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import List, Tuple

import uvicorn
from playwright.sync_api import Page, expect, sync_playwright

from Backend.Api.app import create_app
from Backend.Rag.config import Config
from Backend.Rag.runtime import build_runtime

DESKTOP = {"width": 1280, "height": 800}
PHONE = {"width": 390, "height": 800}
DIST = Path(__file__).resolve().parents[2] / "Frontend" / "dist"

NOTE = """# Office pets

Dogs are allowed in the office on Fridays. Please keep them on a lead in the kitchen.

## Cats

Cats are not allowed in the building.
"""


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def serve(app) -> Tuple[uvicorn.Server, threading.Thread, str]:
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    return server, thread, f"http://127.0.0.1:{port}"


class GuideShots:
    def __init__(self, output: Path) -> None:
        self.output = output

    def run(self) -> List[Path]:
        if not (DIST / "index.html").is_file():
            raise SystemExit("Frontend/dist is missing: build the interface first (python main.py serve builds it).")
        self.output.mkdir(parents=True, exist_ok=True)
        saved: List[Path] = []
        with tempfile.TemporaryDirectory(prefix="rag-guide-") as work:
            config = replace(Config(), storage_dir=Path(work) / "Storage")
            runtime = build_runtime(config, Path(":memory:"))
            server, thread, base = serve(create_app(config, runtime, DIST))
            note = Path(work) / "Office-Pets.md"
            note.write_text(NOTE, encoding="utf-8")
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch()
                    saved += self._library(browser, base, note)
                    saved += self._ask(browser, base)
                    saved += self._library_tools(browser, base)
                    saved += self._quality(browser, base)
                    saved += self._phone_and_dark(browser, base)
                    browser.close()
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                runtime.library.close()
        return saved

    # ------------------------------------------------------------------ helpers

    def _page(self, browser, size, theme="light") -> Page:
        return browser.new_context(viewport=size, color_scheme=theme, device_scale_factor=1).new_page()

    def _shot(self, page: Page, name: str, saved: List[Path], full: bool = False) -> None:
        path = self.output / f"{name}.png"
        page.wait_for_timeout(900)  # let the entry animations finish
        if full:
            # A taller window instead of Playwright's full_page mode, which draws the sticky header half faded.
            size = page.viewport_size
            page.evaluate("window.scrollTo(0, 0)")
            page.set_viewport_size({"width": size["width"], "height": page.evaluate("document.documentElement.scrollHeight")})
            page.wait_for_timeout(500)
            page.screenshot(path=str(path))
            page.set_viewport_size(size)
        else:
            page.screenshot(path=str(path))
        saved.append(path)

    # ------------------------------------------------------------------ the shots

    def _library(self, browser, base: str, note: Path) -> List[Path]:
        saved: List[Path] = []
        page = self._page(browser, DESKTOP)
        page.goto(f"{base}/library")
        expect(page.get_by_text("No documents yet")).to_be_visible()
        self._shot(page, "01-library-empty", saved)
        page.get_by_role("button", name="Load sample documents").click()
        expect(page.locator(".doc")).to_have_count(6)
        page.get_by_test_id("file-input").set_input_files(str(note))
        expect(page.locator(".doc")).to_have_count(7)
        expect(page.get_by_text("Added 1 document")).to_be_visible()
        page.evaluate("window.scrollTo(0, 0)")
        self._shot(page, "02-library-filled", saved, full=True)
        page.context.close()
        return saved

    def _ask(self, browser, base: str) -> List[Path]:
        saved: List[Path] = []
        page = self._page(browser, DESKTOP)
        page.goto(base)
        expect(page.get_by_role("heading", name="Ask your documents")).to_be_visible()
        self._shot(page, "03-ask-empty", saved)
        page.get_by_role("button", name="How often should I descale the Nimbus machine?").click()
        expect(page.get_by_text("Cites its sources")).to_be_visible()
        page.get_by_role("button", name="Show source 1").first.click()
        self._shot(page, "04-ask-answer", saved, full=True)
        for text in ("What is 2450 * 0.18?", "What is the capital of France?"):
            self._type(page, text)
        expect(page.get_by_text("Not in your documents")).to_be_visible()
        self._shot(page, "05-ask-refused", saved, full=True)
        page.get_by_role("button", name="Clear the conversation").click()
        page.get_by_role("button", name="Office-Pets").click()
        self._type(page, "Are dogs allowed in the office?")
        expect(page.get_by_text("Cites its sources")).to_be_visible()
        self._shot(page, "06-ask-scope", saved, full=True)
        page.context.close()
        return saved

    @staticmethod
    def _type(page: Page, text: str) -> None:
        box = page.get_by_role("textbox", name="Your question")
        box.fill(text)
        box.press("Enter")
        page.wait_for_timeout(600)

    def _library_tools(self, browser, base: str) -> List[Path]:
        saved: List[Path] = []
        page = self._page(browser, DESKTOP)
        page.goto(f"{base}/library")
        page.get_by_role("button", name="Passages").first.click()
        expect(page.get_by_role("dialog")).to_be_visible()
        self._shot(page, "07-passages", saved)
        page.get_by_role("button", name="Close").click()
        page.get_by_role("textbox", name="Search the passages").fill("how do I fix a flat tyre")
        page.keyboard.press("Enter")
        page.wait_for_timeout(700)
        page.get_by_role("heading", name="Search lab").scroll_into_view_if_needed()
        self._shot(page, "08-search-lab", saved, full=True)
        page.context.close()
        return saved

    def _quality(self, browser, base: str) -> List[Path]:
        saved: List[Path] = []
        page = self._page(browser, {"width": 1280, "height": 1000})
        page.goto(f"{base}/quality")
        page.get_by_role("button", name="Run the quality checks").click()
        expect(page.get_by_text("The quality gate passed.")).to_be_visible(timeout=60000)
        page.wait_for_timeout(1200)
        self._shot(page, "09-quality", saved)  # the top part only: rings and the first questions
        page.context.close()
        return saved

    def _phone_and_dark(self, browser, base: str) -> List[Path]:
        saved: List[Path] = []
        phone = self._page(browser, PHONE)
        phone.goto(base)
        phone.get_by_role("button", name="How do I fix a puncture?").click()
        expect(phone.get_by_text("Cites its sources")).to_be_visible()
        phone.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")  # the end of the thread sits above the text box
        self._shot(phone, "10-phone-answer", saved)
        phone.context.close()
        dark = self._page(browser, DESKTOP, theme="dark")
        dark.goto(base)
        dark.get_by_role("button", name="What encryption does Stashly use?").click()
        expect(dark.get_by_text("Cites its sources")).to_be_visible()
        self._shot(dark, "11-dark-theme", saved, full=True)
        dark.context.close()
        return saved
