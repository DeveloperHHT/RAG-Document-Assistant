"""Turns a Markdown document into a PDF with a cover, a table of contents and page numbers (Chromium `page.pdf()`).

Two passes: the first does not know the page numbers; they are read back from the PDF and the table of contents
is drawn again with the right ones.
"""

from __future__ import annotations

import html
import logging
import re
from datetime import date
from pathlib import Path
from string import Template
from typing import Dict, List

from pdfminer.high_level import extract_text
from pdfminer.pdfpage import PDFPage
from playwright.sync_api import Browser
from pypdf import PdfReader, PdfWriter

from Scripts.Guide.markdown_lite import Document, MarkdownRenderer

logging.getLogger("pdfminer").setLevel(logging.ERROR)  # font parsing warnings are noise

PLACEHOLDER = "–"

FOOTER = """
<div style="width:100%; padding:0 16mm; font-family:-apple-system,'Helvetica Neue',Arial,sans-serif; font-size:7.5pt; color:#5d5a7a; display:flex; justify-content:space-between; align-items:center;">
  <span style="display:inline-flex; align-items:center; gap:6px;">
    <span style="display:inline-block; width:14px; height:3px; border-radius:2px; background:#5b47e0;"></span>
    {label} &middot; v{version}
  </span>
  <span><span class="pageNumber"></span> / <span class="totalPages"></span></span>
</div>
"""


def english_date(day: date) -> str:
    return f"{day.day} {day.strftime('%B %Y')}"


class GuidePdfBuilder:
    """`build()` reads the Markdown, writes the HTML and the PDF, and returns the page count."""

    def __init__(self, markdown_path: Path, pdf_path: Path, version: str, templates_dir: Path, subtitle: str, footer_label: str) -> None:
        self.subtitle = subtitle
        self.footer_label = footer_label
        self.markdown_path = markdown_path
        self.pdf_path = pdf_path
        self.version = version
        self.templates_dir = templates_dir

    # ------------------------------------------------------------------ HTML

    def _document(self) -> Document:
        renderer = MarkdownRenderer(self.markdown_path.parent)
        document = renderer.render(self.markdown_path.read_text(encoding="utf-8"))
        if renderer.missing_images:
            raise FileNotFoundError("The document refers to images that do not exist (take the screenshots first): " + ", ".join(sorted(set(renderer.missing_images))))
        return document

    def _toc(self, document: Document, pages: Dict[str, int]) -> str:
        rows: List[str] = []
        for chapter in document.chapters:
            heading = chapter.heading
            rows.append(self._toc_row("chapter", heading.number, heading.text, heading.anchor, pages.get(heading.anchor)))
            for sub in chapter.subheadings:
                rows.append(self._toc_row("sub", sub.number, sub.text, sub.anchor, pages.get(sub.anchor)))
        return "\n".join(rows)

    @staticmethod
    def _toc_row(kind: str, number: str, text: str, anchor: str, page: object) -> str:
        return (
            f'<li class="{kind}"><a href="#{html.escape(anchor)}"><span class="toc-num">{number}</span>'
            f'<span class="toc-title">{html.escape(text)}</span><span class="toc-fill"></span>'
            f'<span class="toc-page">{page if page else PLACEHOLDER}</span></a></li>'
        )

    def render_html(self, pages: Dict[str, int]) -> str:
        document = self._document()
        template = Template((self.templates_dir / "template.html").read_text(encoding="utf-8"))
        return template.substitute(
            title=html.escape(document.title),
            style=(self.templates_dir / "template.css").read_text(encoding="utf-8"),
            lead=document.lead,
            version=html.escape(self.version),
            date=english_date(date.today()),
            subtitle=html.escape(self.subtitle),
            chapter_count=len(document.chapters),
            toc=self._toc(document, pages),
            intro=document.intro_html,
            chapters="\n".join(f'<section class="chapter">{chapter.html}</section>' for chapter in document.chapters),
        )

    # ------------------------------------------------------------------ PDF

    def build(self, browser: Browser, html_path: Path) -> int:
        """Writes the PDF and returns its page count."""
        document = self._document()
        pages: Dict[str, int] = {}
        for attempt in range(3):
            html_path.write_text(self.render_html(pages), encoding="utf-8")
            self._print(browser, html_path)
            found = self.find_pages(document)
            if found == pages:
                break
            pages = found
        else:
            raise RuntimeError("The page numbers in the table of contents did not settle.")
        return self.page_count()

    def _print(self, browser: Browser, html_path: Path) -> None:
        """Prints the body with a footer and the cover without one, then joins them (no page number on the cover)."""
        body_path = self.pdf_path.with_suffix(".body.pdf")
        cover_path = self.pdf_path.with_suffix(".cover.pdf")
        page = browser.new_page()
        try:
            page.goto(html_path.as_uri(), wait_until="load")
            page.wait_for_function("Array.from(document.images).every(i => i.complete && i.naturalWidth > 0)")
            page.emulate_media(media="print")
            common = dict(format="A4", print_background=True, prefer_css_page_size=True)
            page.pdf(
                path=str(body_path),
                display_header_footer=True,
                header_template="<span></span>",
                footer_template=FOOTER.format(version=html.escape(self.version), label=html.escape(self.footer_label)),
                **common,
            )
            page.pdf(path=str(cover_path), page_ranges="1", **common)
        finally:
            page.close()
        try:
            writer = PdfWriter()
            writer.add_page(PdfReader(str(cover_path)).pages[0])
            for body_page in list(PdfReader(str(body_path)).pages)[1:]:
                writer.add_page(body_page)
            writer.add_metadata({"/Title": self.footer_label, "/Author": "RAG Document Assistant", "/Subject": f"Version {self.version}"})
            with self.pdf_path.open("wb") as handle:
                writer.write(handle)
        finally:
            body_path.unlink(missing_ok=True)
            cover_path.unlink(missing_ok=True)

    def page_count(self) -> int:
        with self.pdf_path.open("rb") as handle:
            return sum(1 for _ in PDFPage.get_pages(handle))

    def find_pages(self, document: Document) -> Dict[str, int]:
        """Finds the page (1-based) of every heading in the PDF; raises if one is missing."""
        total = self.page_count()
        texts = [self._normalize(extract_text(str(self.pdf_path), page_numbers=[index])) for index in range(total)]
        result: Dict[str, int] = {}
        cursor = 1  # page 0 is the cover
        for chapter in document.chapters:
            heading = chapter.heading
            label = self._normalize(f"{heading.number} {heading.text}")
            start = next((i for i in range(cursor, total) if not texts[i].startswith("Contents") and (texts[i].startswith(label) or label in texts[i][:100])), None)
            if start is None:
                raise RuntimeError(f"Chapter heading not found in the PDF: {label}")
            result[heading.anchor] = start + 1
            cursor = start
            position = start
            for sub in chapter.subheadings:
                sub_label = self._normalize(f"{sub.number} {sub.text}")
                found = next((i for i in range(position, total) if sub_label in texts[i]), None)
                if found is None:
                    raise RuntimeError(f"Sub-heading not found in the PDF: {sub_label}")
                result[sub.anchor] = found + 1
                position = found
        return result

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()
