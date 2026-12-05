"""In-memory search structures: a dense matrix and a BM25 index built from the same chunks."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Set

import numpy as np

from .text import content_terms


@dataclass(frozen=True)
class StoredChunk:
    id: int
    document_id: int
    document: str
    ordinal: int
    page: int
    section: str
    text: str


@dataclass(frozen=True)
class Hit:
    chunk: StoredChunk
    score: float  # 0..1, mix of the two scores below
    dense: float  # cosine similarity
    lexical: float  # BM25, scaled so that the best chunk for this question is 1
    support: float  # weight of the question's content words found in this chunk, as a share of all of them
    weights: Mapping[str, float]  # how much each question word counts (rare words count more); shared by the hits of one search


class SearchIndex:
    """Holds every chunk of the library. Rebuilt in full after a change; a library of a few thousand chunks takes milliseconds."""

    def __init__(self, chunks: Sequence[StoredChunk], vectors: np.ndarray, k1: float = 1.5, b: float = 0.75) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("every chunk needs exactly one vector")
        self.chunks: List[StoredChunk] = list(chunks)
        self.vectors = vectors.astype(np.float32, copy=False) if len(chunks) else np.zeros((0, 1), dtype=np.float32)
        self._k1, self._b = k1, b
        self._terms: List[Counter] = [Counter(content_terms(chunk.text)) for chunk in self.chunks]
        self._lengths = np.array([sum(counter.values()) for counter in self._terms], dtype=np.float32)
        self._average = float(self._lengths.mean()) if len(self.chunks) else 0.0
        document_frequency: Counter = Counter()
        for counter in self._terms:
            document_frequency.update(counter.keys())
        total = len(self.chunks)
        self._idf: Dict[str, float] = {
            term: math.log(1.0 + (total - count + 0.5) / (count + 0.5)) for term, count in document_frequency.items()
        }

    def __len__(self) -> int:
        return len(self.chunks)

    def bm25(self, query_terms: Sequence[str]) -> np.ndarray:
        scores = np.zeros(len(self.chunks), dtype=np.float32)
        if not self.chunks or self._average == 0:
            return scores
        for term in set(query_terms):
            idf = self._idf.get(term)
            if idf is None:
                continue
            for i, counter in enumerate(self._terms):
                tf = counter.get(term, 0)
                if tf:
                    norm = tf + self._k1 * (1 - self._b + self._b * self._lengths[i] / self._average)
                    scores[i] += idf * tf * (self._k1 + 1) / norm
        return scores

    def _weights(self, terms: Set[str]) -> Dict[str, float]:
        """How much each question word counts. A word that appears nowhere in the library counts the most: if the
        question asks about something the documents never mention, the answer cannot be in them."""
        ceiling = 1.5 * math.log(1.0 + (len(self.chunks) + 0.5) / 0.5)
        return {term: self._idf.get(term, ceiling) for term in terms}

    def search(self, query: str, query_vector: np.ndarray, k: int, document_ids: Optional[Set[int]] = None) -> List[Hit]:
        if not self.chunks:
            return []
        terms = content_terms(query)
        wanted = set(terms)
        weights = self._weights(wanted)
        total_weight = sum(weights.values())
        lexical = self.bm25(terms)
        dense = self.vectors @ query_vector.astype(np.float32)
        top = float(lexical.max()) if lexical.size else 0.0
        scaled = lexical / top if top > 0 else lexical
        mixed = 0.5 * np.clip(dense, 0, 1) + 0.5 * scaled
        allowed = [i for i, chunk in enumerate(self.chunks) if document_ids is None or chunk.document_id in document_ids]
        allowed.sort(key=lambda i: float(mixed[i]), reverse=True)
        hits: List[Hit] = []
        for i in allowed[: max(1, k)]:
            found = sum(weight for term, weight in weights.items() if term in self._terms[i])
            support = found / total_weight if total_weight else 0.0
            hits.append(Hit(self.chunks[i], float(mixed[i]), float(dense[i]), float(scaled[i]), support, weights))
        return hits
