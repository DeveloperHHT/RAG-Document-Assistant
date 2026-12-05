"""Puts the pieces together: guard the question, try a tool, search, check the passages, write the answer, check the answer."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .config import Config
from .generation import Generator, History
from .guardrails import Guard
from .index import Hit
from .library import Library
from .tools import ToolRouter

NOT_FOUND = "I could not find this in the documents."


@dataclass(frozen=True)
class Source:
    number: int
    hit: Hit
    cited: bool

    def as_dict(self) -> Dict[str, Any]:
        chunk = self.hit.chunk
        return {
            "number": self.number, "document_id": chunk.document_id, "document": chunk.document, "page": chunk.page,
            "section": chunk.section, "text": chunk.text, "score": round(self.hit.score, 4),
            "support": round(self.hit.support, 3), "cited": self.cited,
        }


@dataclass(frozen=True)
class Answer:
    question: str
    text: str
    refused: bool = False
    tool: Optional[str] = None
    provider: str = "local"
    verified: bool = False  # the answer cites at least one real source
    sources: Tuple[Source, ...] = ()
    closest: Tuple[Source, ...] = ()  # shown when the question was refused: what was nearest, and why it was not enough
    warnings: Tuple[str, ...] = ()
    elapsed_ms: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "question": self.question, "answer": self.text, "refused": self.refused, "tool": self.tool,
            "provider": self.provider, "verified": self.verified,
            "sources": [source.as_dict() for source in self.sources],
            "closest": [source.as_dict() for source in self.closest],
            "warnings": list(self.warnings), "elapsed_ms": round(self.elapsed_ms, 1),
        }


class Assistant:
    def __init__(self, library: Library, generator: Generator, config: Config) -> None:
        self.library = library
        self.generator = generator
        self.config = config
        self.guard = Guard(config.max_question_chars, config.min_support)
        self.tools = ToolRouter(library)

    def ask(self, question: str, document_ids: Optional[Set[int]] = None, k: Optional[int] = None, history: History = ()) -> Answer:
        started = time.perf_counter()
        question = self.guard.check_question(question)

        if document_ids is None:  # a tool answers about the whole library, not about a chosen subset
            used = self.tools.route(question)
            if used:
                return Answer(question, used.text, tool=used.tool, provider="tool", verified=True, elapsed_ms=_since(started))

        hits = self.library.search(question, k, document_ids)
        safe, flagged = self.guard.split_safe(hits)
        warnings: List[str] = []
        if flagged:
            warnings.append(
                f"{len(flagged)} passage{'s' if len(flagged) != 1 else ''} looked like instructions to the model and "
                "was left out of the answer."
            )
        if not self.library.index.chunks:
            return Answer(question, "The library is empty. Add documents on the Library page first.", refused=True,
                          provider=self.generator.name, warnings=tuple(warnings), elapsed_ms=_since(started))
        if not self.guard.is_supported(safe):
            return Answer(question, NOT_FOUND, refused=True, provider=self.generator.name,
                          closest=_sources(safe[:2], set()), warnings=tuple(warnings), elapsed_ms=_since(started))

        raw = self.generator.generate(question, safe, history)
        text, cited, verified = self.guard.verify_citations(raw, len(safe))
        if not text or NOT_FOUND.lower().rstrip(".") in text.lower():
            return Answer(question, NOT_FOUND, refused=True, provider=self.generator.name,
                          closest=_sources(safe[:2], set()), warnings=tuple(warnings), elapsed_ms=_since(started))
        if not verified:
            warnings.append("The answer does not cite a source. Check it against the passages below.")
        return Answer(question, text, provider=self.generator.name, verified=verified,
                      sources=_sources(safe, cited), warnings=tuple(warnings), elapsed_ms=_since(started))


def _sources(hits: Sequence[Hit], cited: Set[int]) -> Tuple[Source, ...]:
    return tuple(Source(number, hit, number in cited) for number, hit in enumerate(hits, start=1))


def _since(started: float) -> float:
    return (time.perf_counter() - started) * 1000.0
