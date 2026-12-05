"""The web API. One FastAPI app serves it and, when it is built, the React interface too."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from version import __version__

from ..Rag.config import ROOT, Config
from ..Rag.documents import DocumentError
from ..Rag.evals import GATE, EvalReport, run_evals
from ..Rag.generation import ProviderError
from ..Rag.guardrails import QuestionError
from ..Rag.library import LibraryError
from ..Rag.runtime import Runtime, build_runtime

FRONTEND_DIST = ROOT / "Frontend" / "dist"


class Turn(BaseModel):
    question: str = Field(max_length=1500)
    answer: str = Field(max_length=6000)


class AskRequest(BaseModel):
    question: str
    document_ids: Optional[List[int]] = None
    top_k: Optional[int] = Field(default=None, ge=1, le=8)
    history: List[Turn] = Field(default_factory=list, max_length=6)


def create_app(config: Optional[Config] = None, runtime: Optional[Runtime] = None, dist: Optional[Path] = None) -> FastAPI:
    runtime = runtime or build_runtime(config)
    config = runtime.config
    library, assistant = runtime.library, runtime.assistant
    app = FastAPI(title="RAG Document Assistant", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    last_eval: Dict[str, Any] = {"report": None}
    eval_lock = threading.Lock()

    @app.exception_handler(QuestionError)
    async def _question(_, error: QuestionError):
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(ProviderError)
    async def _provider(_, error: ProviderError):
        return JSONResponse({"detail": str(error)}, status_code=502)

    @app.exception_handler(LibraryError)
    async def _library(_, error: LibraryError):
        return JSONResponse({"detail": str(error)}, status_code=404)

    # ------------------------------------------------------------------ status

    @app.get("/api/status")
    def status() -> Dict[str, Any]:
        documents = library.documents()
        return {
            "version": __version__,
            "provider": assistant.generator.name,
            "model": getattr(assistant.generator, "model", None),
            "embedder": library.embedder.name,
            "documents": len(documents),
            "chunks": sum(info.chunks for info in documents),
            "samples_loaded": any(info.sample for info in documents),
            "settings": {"chunk_words": config.chunk_words, "chunk_overlap": config.chunk_overlap, "top_k": config.top_k,
                         "min_support": config.min_support, "max_upload_mb": config.max_upload_bytes // (1024 * 1024)},
        }

    # ------------------------------------------------------------------ documents

    @app.get("/api/documents")
    def documents() -> List[Dict[str, Any]]:
        return [info.as_dict() for info in library.documents()]

    @app.post("/api/documents")
    async def upload(files: List[UploadFile] = File(...)) -> Dict[str, Any]:
        added: List[Dict[str, Any]] = []
        duplicates: List[str] = []
        errors: List[Dict[str, str]] = []
        for file in files:
            name = file.filename or "document"
            data = await file.read(config.max_upload_bytes + 1)
            try:
                result = library.add(name, data)
            except (DocumentError, LibraryError) as error:
                errors.append({"name": name, "error": str(error)})
                continue
            (duplicates if result.duplicate else added).append(result.document.name if result.duplicate else result.document.as_dict())  # type: ignore[arg-type]
        return {"added": added, "duplicates": duplicates, "errors": errors}

    @app.post("/api/documents/samples")
    def add_samples() -> Dict[str, Any]:
        return {"added": runtime.load_samples()}

    @app.delete("/api/documents/{document_id}")
    def remove(document_id: int) -> Dict[str, Any]:
        library.remove(document_id)
        return {"removed": document_id}

    @app.delete("/api/documents")
    def remove_all(samples_only: bool = False) -> Dict[str, Any]:
        return {"removed": library.clear(only_samples=samples_only)}

    @app.get("/api/documents/{document_id}/chunks")
    def chunks(document_id: int) -> Dict[str, Any]:
        info = library.document(document_id)
        return {"document": info.as_dict(), "chunks": [
            {"ordinal": c.ordinal, "page": c.page, "section": c.section, "text": c.text} for c in library.chunks_of(document_id)]}

    # ------------------------------------------------------------------ asking

    @app.post("/api/ask")
    def ask(request: AskRequest) -> Dict[str, Any]:
        ids = set(request.document_ids) if request.document_ids else None
        history = [(turn.question, turn.answer) for turn in request.history]
        return assistant.ask(request.question, ids, request.top_k, history).as_dict()

    @app.get("/api/search")
    def search(q: str = Query(min_length=1, max_length=1500), k: int = Query(4, ge=1, le=10)) -> List[Dict[str, Any]]:
        return [
            {"document": hit.chunk.document, "document_id": hit.chunk.document_id, "page": hit.chunk.page,
             "section": hit.chunk.section, "text": hit.chunk.text, "score": round(hit.score, 4),
             "dense": round(hit.dense, 4), "lexical": round(hit.lexical, 4), "support": round(hit.support, 3)}
            for hit in library.search(q, k)
        ]

    # ------------------------------------------------------------------ quality

    @app.post("/api/evals")
    def run_quality_checks() -> Dict[str, Any]:
        if not eval_lock.acquire(blocking=False):
            raise HTTPException(409, "A quality check is already running.")
        try:
            report: EvalReport = run_evals(config)
            last_eval["report"] = report.as_dict()
            return last_eval["report"]
        finally:
            eval_lock.release()

    @app.get("/api/evals")
    def last_quality_checks() -> Dict[str, Any]:
        return last_eval["report"] or {"results": [], "metrics": {}, "gate": GATE, "gate_failures": [], "passed": None,
                                       "provider": assistant.generator.name, "ran_at": None}

    # ------------------------------------------------------------------ interface

    dist = dist or FRONTEND_DIST
    if (dist / "index.html").is_file():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "Not found")
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    return app
