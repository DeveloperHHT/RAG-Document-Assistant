"""Builds the React + Vite interface when it is out of date. It only finds Node; it never downloads or installs it."""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

# When any of these is newer than dist/index.html the interface is built again.
_SOURCE_ENTRIES = ("src", "public", "index.html", "package.json", "package-lock.json", "vite.config.ts", "tsconfig.json")


class BuildError(RuntimeError):
    """Installing or building the interface failed."""


@dataclass(frozen=True)
class NodeRuntime:
    node: Path
    npm: Path

    def environment(self) -> Dict[str, str]:
        env = dict(os.environ)
        env["PATH"] = str(self.node.parent) + os.pathsep + env.get("PATH", "")
        return env


def locate_runtime(frontend_dir: Path) -> Optional[NodeRuntime]:
    """The Node inside `Frontend/.node` first, then the one on PATH."""
    for folder in (frontend_dir / ".node" / "bin", None):
        node = (folder / "node") if folder else shutil.which("node")
        npm = (folder / "npm") if folder else shutil.which("npm")
        if node and npm and Path(node).exists() and Path(npm).exists():
            return NodeRuntime(Path(node), Path(npm))
    return None


class FrontendBuilder:
    def __init__(self, frontend_dir: Path, runtime: Optional[NodeRuntime] = None) -> None:
        self._dir = frontend_dir
        self._runtime = runtime

    @property
    def dist_index(self) -> Path:
        return self._dir / "dist" / "index.html"

    def has_project(self) -> bool:
        return (self._dir / "package.json").is_file()

    def needs_install(self) -> bool:
        installed = self._dir / "node_modules" / ".package-lock.json"
        if not installed.is_file():
            return True
        reference = self._dir / "package-lock.json"
        if not reference.is_file():
            reference = self._dir / "package.json"
        return reference.stat().st_mtime > installed.stat().st_mtime

    def needs_build(self) -> bool:
        if not self.dist_index.is_file():
            return True
        built_at = self.dist_index.stat().st_mtime
        return any(path.stat().st_mtime > built_at for path in self._source_files())

    def _source_files(self) -> Iterable[Path]:
        for name in _SOURCE_ENTRIES:
            entry = self._dir / name
            if entry.is_file():
                yield entry
            elif entry.is_dir():
                yield from (item for item in entry.rglob("*") if item.is_file())

    def ensure_built(self, force: bool = False) -> bool:
        """Builds if needed. Returns True when a build ran."""
        if not self.has_project():
            raise BuildError(f"Interface project not found: {self._dir / 'package.json'}")
        if not force and not self.needs_build() and not self.needs_install():
            return False
        runtime = self._runtime or locate_runtime(self._dir)
        if runtime is None:
            raise BuildError(
                "Node.js is needed to build the interface but was not found.\n"
                "Install Node 20+ (https://nodejs.org) or put it in Frontend/.node/, "
                "or start with --skip-build and a prebuilt Frontend/dist."
            )
        self._runtime = runtime
        if force or self.needs_install():
            has_lock = (self._dir / "package-lock.json").is_file()
            self._run(runtime, [str(runtime.npm), "ci" if has_lock else "install", "--no-audit", "--no-fund"])
        self._run(runtime, [str(runtime.npm), "run", "build"])
        if not self.dist_index.is_file():
            raise BuildError("The build finished but dist/index.html was not created.")
        return True

    def _run(self, runtime: NodeRuntime, command: List[str]) -> None:
        print(f"[interface] {Path(command[0]).name} {' '.join(command[1:])}", flush=True)
        result = subprocess.run(command, cwd=self._dir, env=runtime.environment(), check=False)
        if result.returncode != 0:
            raise BuildError(f"Command failed (exit code {result.returncode}): {' '.join(command)}")
