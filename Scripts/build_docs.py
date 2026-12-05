"""Builds the illustrated user guide: `Docs/User-Guide.pdf` (with real screenshots of the interface).

    PATH="$PWD/Frontend/.node/bin:$PATH" .venv/bin/python Scripts/build_docs.py             # screenshots + the PDF
    .venv/bin/python Scripts/build_docs.py --pdf-only                                        # PDF only (screenshots exist)
    .venv/bin/python Scripts/build_docs.py --shots-only

The screenshots come from a real server on a free port with a temporary library of the sample documents; it is stopped afterwards. The text lives in `Docs/User-Guide.md`; the PDF is its formatted version.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from Scripts.Guide.pdf_builder import GuidePdfBuilder  # noqa: E402
from Scripts.Guide.screenshots import GuideShots  # noqa: E402
from version import __version__  # noqa: E402

DOCS = ROOT / "Docs"
TEMPLATES = Path(__file__).resolve().parent / "Guide"
DOCUMENTS = (
    ("User-Guide", "An illustrated guide to the web interface", "RAG Document Assistant User Guide"),
)


def build_pdf() -> None:
    with tempfile.TemporaryDirectory(prefix="rag-docs-") as work, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for name, subtitle, footer in DOCUMENTS:
                builder = GuidePdfBuilder(DOCS / f"{name}.md", DOCS / f"{name}.pdf", __version__, TEMPLATES, subtitle, footer)
                pages = builder.build(browser, Path(work) / f"{name}.html")
                print(f"{name}.pdf: {pages} pages, {(DOCS / f'{name}.pdf').stat().st_size / 1_048_576:.1f} MB")
        finally:
            browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--shots-only", action="store_true")
    mode.add_argument("--pdf-only", action="store_true")
    args = parser.parse_args()
    if not args.pdf_only:
        saved = GuideShots(DOCS / "Screenshots").run()
        print(f"{len(saved)} screenshots written to Docs/Screenshots")
    if not args.shots_only:
        build_pdf()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
