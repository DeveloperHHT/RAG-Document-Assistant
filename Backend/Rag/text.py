"""Small text helpers shared by the index, the retriever and the answer writer."""
from __future__ import annotations

import re
from typing import List

STOPWORDS = frozenset(
    """a about after again all also am an and any are as at be because been before being between both but by can could did do does
    doing down during each few for from further had has have having he her here hers him his how i if in into is it its just me more
    most my no nor not now of off on once only or other our out over own same she should so some such than that the their them then
    there these they this those through to too under until up very was we were what when where which while who whom why will with
    would you your yours
    often long much many mean means meant get gets got need needs take takes tell please far apart use used uses
    kind way thing things someone anyone""".split()
)

_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_MARKER = re.compile(r"^(?:[-*+•]|\d{1,3}[.)])\s+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


def stem(word: str) -> str:
    """A very light suffix stripper, enough to match "descaling" with "descale" and "filters" with "filter"."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suffix in ("ingly", "edly", "ions", "ion", "ing", "ies", "ied", "ed", "es", "s", "ly"):
        if word.endswith(suffix) and len(word) - len(suffix) >= (6 if suffix.startswith("ion") else 3):
            base = word[: -len(suffix)]
            if suffix in ("ies", "ied"):
                return base + "y"
            if suffix in ("ing", "ed") and len(base) > 3 and base[-1] == base[-2] and base[-1] not in "ls":
                base = base[:-1]
            if suffix in ("ing", "ed", "es") and base.endswith("e"):
                base = base[:-1]
            return base
    return word[:-1] if word.endswith("e") and len(word) > 4 else word


def words(text: str) -> List[str]:
    return [match.group(0).lower() for match in _WORD.finditer(text)]


def content_terms(text: str) -> List[str]:
    """Stemmed words without stopwords, in order (with repeats)."""
    return [stem(word) for word in words(text) if word not in STOPWORDS]


def sentences(text: str) -> List[str]:
    """Splits on sentence ends and on line breaks, so list items and headings do not glue together."""
    result: List[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        marker = _MARKER.match(line)  # "1. Take" must not be cut after the "1."
        prefix = marker.group(0) if marker else ""
        parts = [part.strip() for part in _SENTENCE_END.split(line[len(prefix):]) if part.strip()]
        if parts:
            parts[0] = prefix + parts[0]
        result.extend(parts)
    return result


def shorten(text: str, limit: int = 240) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
