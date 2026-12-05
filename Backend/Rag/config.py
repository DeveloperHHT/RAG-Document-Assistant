"""Settings. Everything has a default that works offline; secrets only ever come from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parents[2]

PROVIDERS = ("local", "anthropic", "openai", "gemini")


@dataclass(frozen=True)
class Config:
    root: Path = ROOT
    storage_dir: Path = ROOT / "Storage"
    samples_dir: Path = ROOT / "Data" / "Samples"
    eval_file: Path = ROOT / "Evals" / "cases.json"

    # chunking: sizes are counted in words
    chunk_words: int = 110
    chunk_overlap: int = 25

    # retrieval
    top_k: int = 4
    embedding_dim: int = 1024
    # share of the question's content words that the best chunk must contain before an answer is attempted
    min_support: float = 0.5

    # limits
    max_upload_bytes: int = 15 * 1024 * 1024
    max_question_chars: int = 1500
    max_documents: int = 200

    # answer generation: "local" needs no key and no network
    provider: str = "local"
    model: str = ""
    # filled from the environment by from_env(); never written to disk or sent to the interface
    api_key: str = field(default="", repr=False)
    request_timeout: float = 60.0

    @property
    def database_path(self) -> Path:
        return self.storage_dir / "library.sqlite3"

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Config":
        provider = env.get("RAG_PROVIDER", "local").strip().lower() or "local"
        if provider not in PROVIDERS:
            raise ValueError(f"RAG_PROVIDER must be one of {', '.join(PROVIDERS)} (got {provider!r})")
        key_names = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}
        api_key = env.get(key_names[provider], "") if provider in key_names else ""
        if provider in key_names and not api_key:
            raise ValueError(f"RAG_PROVIDER={provider} needs the {key_names[provider]} environment variable.")
        storage = Path(env["RAG_STORAGE"]).expanduser() if env.get("RAG_STORAGE") else ROOT / "Storage"
        return cls(storage_dir=storage, provider=provider, model=env.get("RAG_MODEL", ""), api_key=api_key)
