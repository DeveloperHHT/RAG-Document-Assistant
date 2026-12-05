"""Turning text into vectors.

`HashingEmbedder` needs no model download and no key: words, word pairs and letter triples are hashed into a fixed
number of buckets (the "hashing trick"). Two texts get similar vectors when they share words, word forms or spelling.
It does not know that "car" and "automobile" mean the same; a neural embedding model does. The `Embedder` interface
is small so such a model can be plugged in later without touching the rest.
"""
from __future__ import annotations

import math
import zlib
from typing import Dict, List, Protocol, Sequence

import numpy as np

from .text import STOPWORDS, stem, words


class Embedder(Protocol):
    dim: int
    name: str

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """One L2-normalised row per text."""


class HashingEmbedder:
    name = "hashing-1"

    def __init__(self, dim: int = 1024) -> None:
        if dim < 64:
            raise ValueError("dim must be at least 64")
        self.dim = dim

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for feature, weight in self._features(text).items():
                digest = zlib.crc32(feature.encode("utf-8"))
                sign = 1.0 if (digest >> 31) & 1 else -1.0
                matrix[row, digest % self.dim] += sign * weight
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return matrix / norms

    @staticmethod
    def _features(text: str) -> Dict[str, float]:
        tokens = [word for word in words(text) if word not in STOPWORDS]
        stems = [stem(word) for word in tokens]
        counts: Dict[str, float] = {}
        for item in stems:
            counts["w:" + item] = counts.get("w:" + item, 0.0) + 1.0
        for left, right in zip(stems, stems[1:]):
            counts["b:" + left + " " + right] = counts.get("b:" + left + " " + right, 0.0) + 1.0
        for word in tokens:
            if len(word) >= 5:  # letter triples make a typo or a different word form still overlap
                padded = f"^{word}$"
                for i in range(len(padded) - 2):
                    key = "t:" + padded[i : i + 3]
                    counts[key] = counts.get(key, 0.0) + 1.0
        # sub-linear weights: a word said ten times counts about 3.3 times, not 10
        return {key: (1.0 + math.log(value)) * (0.35 if key.startswith("t:") else 1.0) for key, value in counts.items()}


def make_embedder(dim: int) -> Embedder:
    return HashingEmbedder(dim)
