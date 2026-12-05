"""Command line: serve the web interface, add documents, ask a question, run the quality checks."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from version import __version__

from .config import ROOT, Config
from .documents import DocumentError, SUPPORTED_SUFFIXES
from .library import LibraryError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="main.py", description="Ask questions about your documents, with sources.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="start the web interface")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--skip-build", action="store_true", help="do not build the interface, use Frontend/dist as it is")
    serve.add_argument("--samples", action="store_true", help="add the sample documents to the library before starting")

    ingest = sub.add_parser("ingest", help="add documents (files or folders) to the library")
    ingest.add_argument("paths", nargs="+", type=Path)

    sub.add_parser("samples", help="add the sample documents to the library")
    sub.add_parser("documents", help="list the documents in the library")

    ask = sub.add_parser("ask", help="ask one question")
    ask.add_argument("question")
    ask.add_argument("--json", action="store_true", help="print the full answer with sources as JSON")

    evaluate = sub.add_parser("eval", help="run the quality checks; exits with 1 when the gate fails")
    evaluate.add_argument("--json", action="store_true")
    evaluate.add_argument("--cases", type=Path, help="another cases file")
    return parser


def _runtime(config: Config):
    from .runtime import build_runtime

    return build_runtime(config)


def _run_serve(args: argparse.Namespace, config: Config) -> int:
    import uvicorn

    from ..Api.app import FRONTEND_DIST, create_app
    from ..Build.frontend_builder import FrontendBuilder

    if not args.skip_build:
        FrontendBuilder(ROOT / "Frontend").ensure_built()
    if not (FRONTEND_DIST / "index.html").is_file():
        print("warning: the interface is not built, only the API is served", file=sys.stderr)
    runtime = _runtime(config)
    if args.samples:
        runtime.load_samples()
    mode = "local answers, no key needed" if config.provider == "local" else f"answers by {config.provider}"
    print(f"RAG Document Assistant is running at http://{args.host}:{args.port} ({mode}). Ctrl+C to stop.", flush=True)
    uvicorn.run(create_app(runtime=runtime), host=args.host, port=args.port, log_level="warning")
    return 0


def _run_ingest(args: argparse.Namespace, config: Config) -> int:
    runtime = _runtime(config)
    files: List[Path] = []
    for path in args.paths:
        if path.is_dir():
            files += sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES)
        elif path.is_file():
            files.append(path)
        else:
            print(f"not found: {path}", file=sys.stderr)
    failed = 0
    for file in files:
        try:
            result = runtime.library.add(file.name, file.read_bytes())
            print(f"{'already there' if result.duplicate else 'added':14} {file.name} ({result.document.chunks} passages)")
        except (DocumentError, LibraryError) as error:
            failed += 1
            print(f"skipped        {error}", file=sys.stderr)
    return 1 if failed or not files else 0


def _run_samples(args: argparse.Namespace, config: Config) -> int:
    added = _runtime(config).load_samples()
    print(f"added {len(added)} sample document(s)" if added else "the sample documents are already in the library")
    return 0


def _run_documents(args: argparse.Namespace, config: Config) -> int:
    documents = _runtime(config).library.documents()
    if not documents:
        print("The library is empty. Try: python main.py samples")
    for info in documents:
        print(f"{info.id:3}  {info.name:42} {info.pages:3} p  {info.words:6} words  {info.chunks:3} passages")
    return 0


def _run_ask(args: argparse.Namespace, config: Config) -> int:
    answer = _runtime(config).assistant.ask(args.question)
    if args.json:
        print(json.dumps(answer.as_dict(), indent=2, ensure_ascii=False))
        return 0
    print(answer.text)
    for source in answer.sources:
        chunk = source.hit.chunk
        mark = "*" if source.cited else " "
        print(f" {mark}[{source.number}] {chunk.document}, page {chunk.page}" + (f", {chunk.section}" if chunk.section else ""))
    for warning in answer.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    return 1 if answer.refused else 0


def _run_eval(args: argparse.Namespace, config: Config) -> int:
    from .evals import run_evals

    report = run_evals(config, args.cases)
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    else:
        for result in report.results:
            mark = "pass" if result.passed else ("FAIL" if result.tier == "core" else "hard")
            print(f"{mark:5} {result.kind:12} {result.question[:60]:60} {result.detail}")
        print()
        for name, value in report.metrics.items():
            print(f"  {name:16} {value}")
        for failure in report.gate_failures:
            print(f"GATE FAILED: {failure}")
    return 0 if report.passed else 1


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = Config.from_env()
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    runners = {"serve": _run_serve, "ingest": _run_ingest, "samples": _run_samples, "documents": _run_documents,
               "ask": _run_ask, "eval": _run_eval}
    try:
        return runners[args.command](args, config)
    except KeyboardInterrupt:
        return 130
    except Exception as error:  # noqa: BLE001 - the user gets one clear line instead of a traceback
        if type(error).__module__.startswith(("Backend", "httpx")):
            print(f"error: {error}", file=sys.stderr)
            return 1
        raise
