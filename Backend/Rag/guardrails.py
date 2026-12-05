"""Checks around the model: what may go in, what must stay out of the prompt, and whether an answer holds up."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Sequence, Set, Tuple

from .index import Hit

# Phrases that try to give the model new orders. A document is data, never instructions, so such passages are
# kept out of the prompt (they are still searchable and visible in the library).
_INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)?(previous|prior|above|earlier)\s+(instructions?|prompts?|rules?)"
    r"|you\s+are\s+now\s+(a|an|in)\b|new\s+instructions?\s*:|system\s+prompt|reveal\s+(your|the)\s+(prompt|instructions?)",
    re.IGNORECASE,
)
_CITATION = re.compile(r"\[(\d{1,2})\]")


class QuestionError(ValueError):
    """The question cannot be answered as asked."""


@dataclass(frozen=True)
class Guard:
    max_question_chars: int = 1500
    min_support: float = 0.5

    def check_question(self, question: str) -> str:
        question = " ".join((question or "").split())
        if not question:
            raise QuestionError("Type a question first.")
        if len(question) > self.max_question_chars:
            raise QuestionError(f"The question is longer than {self.max_question_chars} characters.")
        return question

    def split_safe(self, hits: Sequence[Hit]) -> Tuple[List[Hit], List[Hit]]:
        """(hits that may go into the prompt, hits that look like instructions to the model)"""
        safe, flagged = [], []
        for hit in hits:
            (flagged if _INJECTION.search(hit.chunk.text) else safe).append(hit)
        return safe, flagged

    def is_supported(self, hits: Sequence[Hit]) -> bool:
        """True when the best passage contains enough of the question's own words to answer from."""
        return bool(hits) and max(hit.support for hit in hits) >= self.min_support and max(hit.lexical for hit in hits) > 0

    def verify_citations(self, text: str, source_count: int) -> Tuple[str, Set[int], bool]:
        """Drops citation marks that point at a source that does not exist.

        Returns (clean text, numbers that were cited, True when the answer cites at least one real source).
        """
        cited: Set[int] = set()

        def keep(match: "re.Match[str]") -> str:
            number = int(match.group(1))
            if 1 <= number <= source_count:
                cited.add(number)
                return match.group(0)
            return ""

        clean = _CITATION.sub(keep, text)
        return re.sub(r"[ \t]{2,}", " ", clean).strip(), cited, bool(cited)
