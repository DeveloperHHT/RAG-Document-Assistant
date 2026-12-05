"""Builds the objects the command line and the web server share."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .assistant import Assistant
from .config import Config
from .embeddings import make_embedder
from .generation import make_generator
from .library import Library


@dataclass
class Runtime:
    config: Config
    library: Library
    assistant: Assistant

    def load_samples(self) -> List[str]:
        """Adds the sample documents that are not in the library yet. Returns the names that were added."""
        added = []
        for path in sorted(Path(self.config.samples_dir).glob("*.md")):
            result = self.library.add(path.name, path.read_bytes(), sample=True)
            if not result.duplicate:
                added.append(path.name)
        return added


def build_runtime(config: Optional[Config] = None, database: Optional[Path] = None) -> Runtime:
    config = config or Config.from_env()
    library = Library(config, make_embedder(config.embedding_dim), database)
    return Runtime(config, library, Assistant(library, make_generator(config), config))
