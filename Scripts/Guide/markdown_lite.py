"""Kılavuz için küçük bir Markdown -> HTML dönüştürücü.

Yalnızca ``Docs/KullanimKilavuzu.md``'de kullanılan alt küme desteklenir: başlıklar, paragraflar, madde/numaralı listeler,
tablolar, alıntı (çağrı kutusu), görseller (tek ya da yan yana), yatay çizgi; satır içi kalın, italik, kod ve bağlantı.
Dış bağımlılık yoktur (ek paket kurulmaz). Çıktı HTML kaçışlıdır.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BOLD = re.compile(r"\*\*(.+?)\*\*")
ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")
CODE = re.compile(r"`([^`]+)`")
ORDERED = re.compile(r"^\s*(\d+)\.\s+(.*)$")
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
HEADING = re.compile(r"^(#{1,4})\s+(.*)$")
TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")

# Çağrı kutusu türü: alıntının ilk kalın sözcüğüne göre.
WARNING_WORDS = ("important", "warning", "caution", "önemli", "dikkat", "uyarı")


def slugify(text: str) -> str:
    """GitHub benzeri bağlantı kimliği: küçük harf, harf/rakam/tire; Türkçe harfler korunur."""
    lowered = text.replace("İ", "i").lower()  # "İ".lower() birleşik nokta üretir; GitHub gibi düz "i" yapılır
    cleaned = re.sub(r"[^\w\s-]", "", lowered, flags=re.UNICODE)
    return re.sub(r"\s+", "-", cleaned.strip())


@dataclass
class Heading:
    level: int
    text: str
    anchor: str
    number: str = ""


@dataclass
class Document:
    """Dönüştürme sonucu: başlık, giriş, bölümler (HTML) ve içindekiler için başlık listesi."""

    title: str = ""
    lead: str = ""
    intro_html: str = ""
    chapters: List["Chapter"] = field(default_factory=list)

    @property
    def headings(self) -> List[Heading]:
        return [heading for chapter in self.chapters for heading in [chapter.heading, *chapter.subheadings]]


@dataclass
class Chapter:
    heading: Heading
    subheadings: List[Heading] = field(default_factory=list)
    html: str = ""


class MarkdownRenderer:
    """``render(path)`` Markdown dosyasını ``Document`` olarak döndürür. Görsel yolları ``base_dir``'e göre mutlak ``file://`` olur."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.missing_images: List[str] = []
        self._figure_count = 0

    # ------------------------------------------------------------------ genel

    def render(self, source: str) -> Document:
        lines = source.splitlines()
        document = Document()
        blocks = self._blocks(lines)

        chapter: Optional[Chapter] = None
        intro: List[str] = []
        chapter_no = 0
        sub_no = 0
        chunks: List[str] = []

        def flush() -> None:
            nonlocal chunks
            if chapter is not None:
                chapter.html = "\n".join(chunks)
            chunks = []

        for kind, payload in blocks:
            if kind == "heading":
                level, text = payload
                if level == 1:
                    document.title = text
                    continue
                if level == 2:
                    flush()
                    chapter_no += 1
                    sub_no = 0
                    heading = Heading(2, text, slugify(text), str(chapter_no))
                    chapter = Chapter(heading)
                    document.chapters.append(chapter)
                    chunks.append(f'<h2 id="{heading.anchor}"><span class="num">{chapter_no}</span>{self._inline(text)}</h2>')
                    continue
                if chapter is None:
                    continue
                sub_no += 1
                number = f"{chapter_no}.{sub_no}" if level == 3 else ""
                heading = Heading(level, text, slugify(text), number)
                if level == 3:
                    chapter.subheadings.append(heading)
                prefix = f'<span class="num">{number}</span>' if number else ""
                chunks.append(f'<h{level} id="{heading.anchor}">{prefix}{self._inline(text)}</h{level}>')
                continue
            rendered = self._render_block(kind, payload)
            if chapter is None:
                if kind == "paragraph" and not document.lead:
                    document.lead = self._inline(payload)
                else:
                    intro.append(rendered)
            else:
                chunks.append(rendered)
        flush()
        document.intro_html = "\n".join(intro)
        return document

    # ------------------------------------------------------------------ blok ayrıştırma

    def _blocks(self, lines: List[str]) -> List[tuple]:
        blocks: List[tuple] = []
        index = 0
        while index < len(lines):
            line = lines[index]
            stripped = line.strip()
            if not stripped:
                index += 1
                continue
            heading = HEADING.match(stripped)
            if heading:
                blocks.append(("heading", (len(heading.group(1)), heading.group(2).strip())))
                index += 1
            elif stripped.startswith(">"):
                quote: List[str] = []
                while index < len(lines) and lines[index].strip().startswith(">"):
                    quote.append(lines[index].strip()[1:].strip())
                    index += 1
                blocks.append(("quote", " ".join(part for part in quote if part)))
            elif stripped.startswith("|") and index + 1 < len(lines) and TABLE_SEPARATOR.match(lines[index + 1]):
                rows: List[str] = []
                while index < len(lines) and lines[index].strip().startswith("|"):
                    rows.append(lines[index].strip())
                    index += 1
                blocks.append(("table", rows))
            elif ORDERED.match(line):
                items: List[str] = []
                while index < len(lines) and ORDERED.match(lines[index]):
                    items.append(ORDERED.match(lines[index]).group(2))  # type: ignore[union-attr]
                    index += 1
                blocks.append(("ordered", items))
            elif BULLET.match(line):
                items = []
                while index < len(lines) and BULLET.match(lines[index]):
                    items.append(BULLET.match(lines[index]).group(1))  # type: ignore[union-attr]
                    index += 1
                blocks.append(("bullets", items))
            elif set(stripped) <= {"-"} and len(stripped) >= 3:
                blocks.append(("rule", None))
                index += 1
            else:
                paragraph: List[str] = []
                while index < len(lines) and lines[index].strip() and not self._starts_block(lines, index):
                    paragraph.append(lines[index].strip())
                    index += 1
                blocks.append(("paragraph", " ".join(paragraph)))
        return blocks

    @staticmethod
    def _starts_block(lines: List[str], index: int) -> bool:
        line = lines[index]
        stripped = line.strip()
        return bool(
            HEADING.match(stripped)
            or stripped.startswith(">")
            or ORDERED.match(line)
            or BULLET.match(line)
            or (stripped.startswith("|") and index + 1 < len(lines) and TABLE_SEPARATOR.match(lines[index + 1]))
        )

    # ------------------------------------------------------------------ blok çizimi

    def _render_block(self, kind: str, payload) -> str:
        if kind == "paragraph":
            images = IMAGE.findall(payload)
            if images and not IMAGE.sub("", payload).strip():
                return self._figures(images)
            return f"<p>{self._inline(payload)}</p>"
        if kind == "quote":
            return self._callout(payload)
        if kind == "bullets":
            return "<ul>" + "".join(f"<li>{self._inline(item)}</li>" for item in payload) + "</ul>"
        if kind == "ordered":
            return '<ol class="steps">' + "".join(f"<li>{self._inline(item)}</li>" for item in payload) + "</ol>"
        if kind == "table":
            return self._table(payload)
        if kind == "rule":
            return "<hr>"
        return ""

    def _callout(self, text: str) -> str:
        match = re.match(r"\*\*(.+?)\*\*", text)
        label = match.group(1).lower() if match else ""
        tone = "warn" if any(word in label for word in WARNING_WORDS) else "info"
        return f'<aside class="callout callout--{tone}"><p>{self._inline(text)}</p></aside>'

    def _table(self, rows: List[str]) -> str:
        def cells(row: str) -> List[str]:
            return [cell.strip() for cell in row.strip().strip("|").split("|")]

        head, body = cells(rows[0]), [cells(row) for row in rows[2:]]
        out = ["<table><thead><tr>" + "".join(f"<th>{self._inline(cell)}</th>" for cell in head) + "</tr></thead><tbody>"]
        for row in body:
            out.append("<tr>" + "".join(f"<td>{self._inline(cell)}</td>" for cell in row) + "</tr>")
        out.append("</tbody></table>")
        return "".join(out)

    def _figures(self, images: List[tuple]) -> str:
        figures = []
        for alt, source in images:
            path = (self.base_dir / source).resolve()
            if not path.exists():
                self.missing_images.append(source)
            self._figure_count += 1
            figures.append(
                f'<figure><img src="{html.escape(path.as_uri())}" alt="{html.escape(alt)}">'
                f"<figcaption>{html.escape(alt)}</figcaption></figure>"
            )
        css = "gallery" if len(figures) > 1 else "single"
        return f'<div class="figures figures--{css}">' + "".join(figures) + "</div>"

    # ------------------------------------------------------------------ satır içi

    def _inline(self, text: str) -> str:
        placeholders: Dict[str, str] = {}

        def stash(value: str) -> str:
            key = f"\u0000{len(placeholders)}\u0000"
            placeholders[key] = value
            return key

        text = CODE.sub(lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"), text)
        text = LINK.sub(lambda m: stash(self._link(m.group(1), m.group(2))), text)
        text = html.escape(text, quote=False)
        text = BOLD.sub(r"<strong>\1</strong>", text)
        text = ITALIC.sub(r"<em>\1</em>", text)
        for key, value in placeholders.items():
            text = text.replace(key, value)
        return text

    def _link(self, label: str, target: str) -> str:
        label_html = html.escape(label, quote=False)
        if target.startswith("#") or target.startswith("http"):
            return f'<a href="{html.escape(target)}">{label_html}</a>'
        # Diğer belgelere göreli bağlantılar PDF'te tıklanamaz; yalnızca vurgulu metin olarak kalır.
        return f'<span class="doc-link">{label_html}</span>'
