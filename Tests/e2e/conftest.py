"""Browser tests: a real uvicorn server on a free port with its own temporary library, Chromium through Playwright.

They need `playwright install chromium` and a built interface (`python main.py serve` builds it, or `npm run build`
inside Frontend/). They are skipped when either is missing. Leave them out with `pytest -m "not e2e"`.
"""
from __future__ import annotations

import socket
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Callable, Iterator, List

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

import uvicorn  # noqa: E402

from Backend.Api.app import create_app  # noqa: E402
from Backend.Rag.config import Config  # noqa: E402
from Backend.Rag.runtime import build_runtime  # noqa: E402

DIST = Path(__file__).resolve().parents[2] / "Frontend" / "dist"


def pytest_collection_modifyitems(items):
    for item in items:
        if "e2e" in item.nodeid:
            item.add_marker(pytest.mark.e2e)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app) -> Iterator[str]:
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def _start(tmp_path: Path, samples: bool) -> Iterator[str]:
    if not (DIST / "index.html").is_file():
        pytest.skip("Frontend/dist is not built")
    config = replace(Config(), storage_dir=tmp_path / "Storage")
    runtime = build_runtime(config, Path(":memory:"))
    if samples:
        runtime.load_samples()
    yield from _serve(create_app(config, runtime, DIST))
    runtime.library.close()


@pytest.fixture()
def base_url(tmp_path) -> Iterator[str]:
    """A server whose library already holds the six sample documents."""
    yield from _start(tmp_path, samples=True)


@pytest.fixture()
def empty_url(tmp_path) -> Iterator[str]:
    """A server with an empty library (the first-run flow)."""
    yield from _start(tmp_path, samples=False)


@pytest.fixture(scope="session")
def browser():
    with playwright_sync.sync_playwright() as p:
        chromium = p.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture()
def problems() -> List[str]:
    return []


@pytest.fixture()
def open_page(browser, problems) -> Iterator[Callable[..., object]]:
    contexts = []

    def opener(url: str, mobile: bool = False, theme: str = "light"):
        options = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if mobile \
            else {"viewport": {"width": 1280, "height": 860}}
        context = browser.new_context(color_scheme=theme, **options)
        contexts.append(context)
        page = context.new_page()
        page.on("console", lambda m: problems.append(f"console: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: problems.append(f"exception: {e}"))
        page.on("requestfailed", lambda r: problems.append(f"request failed: {r.method} {r.url} {r.failure}"))
        page.goto(url)
        return page

    yield opener
    for context in contexts:
        context.close()
