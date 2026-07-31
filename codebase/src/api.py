from __future__ import annotations

import os
import queue
import threading
import time
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .core.env import load_dotenv_if_available
from .core.scope import ScopeRegistry
from .engine import RagEngine
from .ingestion.chunking import chunk_documents
from .ingestion.loader import load_documents
from .llm.interfaces import LLMGenerationError
from .llm.openai_compatible import OpenAICompatibleGenerator
from .retrieval.embeddings import create_embedding_model
from .retrieval.hybrid import HybridRetriever


load_dotenv_if_available()


class ScopePayload(BaseModel):
    course: str | None = None
    category: str | None = None
    forum_channel_name: str | None = None
    class_name: str | None = None
    channel_ids: list[str] = Field(default_factory=list)
    thread_id: str | None = None


class ChatRequest(BaseModel):
    question: str
    mode: Literal["auto", "official", "sharing", "selected_channel"] = "auto"
    scope: ScopePayload | None = None
    thread_id: str | None = None
    use_llm: bool | None = None


class RetrieveRequest(BaseModel):
    query: str
    mode: Literal["auto", "official", "sharing", "selected_channel"] = "auto"
    scope: ScopePayload | None = None
    thread_id: str | None = None
    top_k: int = 5


@dataclass(slots=True)
class RuntimeConfig:
    snapshot_path: Path
    scope_config_path: Path | None
    embedding_provider: str
    vector_store: str
    use_llm: bool

    @classmethod
    def from_env(cls) -> "RuntimeConfig":
        scope_path = os.getenv("DISCORD_SCOPE_CONFIG")
        return cls(
            snapshot_path=Path(os.getenv("DISCORD_SNAPSHOT_PATH", "data/discord_snapshot_synced_test.json")),
            scope_config_path=Path(scope_path) if scope_path else _default_scope_path(),
            embedding_provider=os.getenv("API_EMBEDDING_PROVIDER", "openai"),
            vector_store=os.getenv("API_VECTOR_STORE", "auto"),
            use_llm=os.getenv("API_USE_LLM", "0").lower() in {"1", "true", "yes"},
        )


@dataclass(slots=True)
class EngineCache:
    config: RuntimeConfig
    engine: RagEngine | None = None
    snapshot_mtime: float | None = None
    last_error: str | None = None

    def get_engine(self, *, use_llm: bool | None = None) -> RagEngine:
        snapshot_mtime = self.config.snapshot_path.stat().st_mtime
        needs_llm = self.config.use_llm if use_llm is None else use_llm
        if self.engine is not None and self.snapshot_mtime == snapshot_mtime:
            return self.engine

        try:
            embedding_model = create_embedding_model(self.config.embedding_provider)  # type: ignore[arg-type]
            retriever = HybridRetriever.from_snapshot(
                self.config.snapshot_path,
                embedding_model=embedding_model,
                vector_store=self.config.vector_store,  # type: ignore[arg-type]
            )
            generator = _optional_generator(needs_llm)
            self.engine = RagEngine(
                retriever,
                grounded_generator=generator,
                scope_registry=ScopeRegistry.from_file(self.config.scope_config_path),
            )
            self.snapshot_mtime = snapshot_mtime
            self.last_error = None
            return self.engine
        except Exception as exc:
            self.last_error = str(exc)
            raise


def create_app() -> FastAPI:
    config = RuntimeConfig.from_env()
    cache = EngineCache(config)
    app = FastAPI(title="Discord Knowledge Finder API")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        snapshot_exists = config.snapshot_path.exists()
        snapshot_stats = _snapshot_stats(config.snapshot_path) if snapshot_exists else {"documents": 0, "chunks": 0}
        return {
            "ok": snapshot_exists,
            "snapshot_path": str(config.snapshot_path),
            "scope_config_path": str(config.scope_config_path) if config.scope_config_path else None,
            "embedding_provider": config.embedding_provider,
            "vector_store": config.vector_store,
            "use_llm": config.use_llm,
            "last_error": cache.last_error,
            **snapshot_stats,
        }

    @app.get("/api/meta")
    def meta() -> dict[str, Any]:
        stats = _snapshot_stats(config.snapshot_path) if config.snapshot_path.exists() else {"documents": 0, "chunks": 0}
        return {
            "sync": {
                "last_synced": _last_synced(config.snapshot_path),
                "indexed_documents": stats["documents"],
                "indexed_chunks": stats["chunks"],
                "status": "fresh" if config.snapshot_path.exists() else "failed",
            }
        }

    @app.post("/api/chat")
    def chat(request: ChatRequest) -> dict[str, Any]:
        started = time.perf_counter()
        engine = cache.get_engine(use_llm=request.use_llm)
        engine_mode = _engine_mode(request.mode)
        response = engine.handle_query(
            request.question,
            mode=engine_mode,
            thread_id=request.thread_id,
            scope=_scope_payload(request.scope, include_filters=request.mode == "selected_channel"),
        )
        payload = response.to_dict()
        payload["metrics"] = _with_runtime_metrics(payload.get("metrics") or {}, started, request.question, payload.get("answer", ""))
        return payload

    @app.post("/api/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        return StreamingResponse(
            _stream_chat_response(cache, request),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/retrieve")
    def retrieve(request: RetrieveRequest) -> dict[str, Any]:
        engine = cache.get_engine(use_llm=False)
        analysis_response = engine.handle_query(
            request.query,
            mode=_engine_mode(request.mode),
            thread_id=request.thread_id,
            scope=_scope_payload(request.scope, include_filters=request.mode == "selected_channel"),
        )
        return analysis_response.to_dict()

    @app.post("/api/sync")
    def sync_status() -> dict[str, Any]:
        cache.engine = None
        cache.snapshot_mtime = None
        return meta()

    return app


def _stream_chat_response(cache: EngineCache, request: ChatRequest):
    """Stream the engine's real pipeline steps as they happen, then the answer tokens.

    ``handle_query`` is synchronous, so it runs on a worker thread and pushes each
    finished step into a queue that this generator drains live.
    """
    started = time.perf_counter()
    yield _sse("start", {"message": "Đã nhận câu hỏi", "question": request.question})

    events: "queue.Queue[dict[str, Any] | None]" = queue.Queue()
    outcome: dict[str, Any] = {}

    def run_engine() -> None:
        try:
            load_started = time.perf_counter()
            engine = cache.get_engine(use_llm=request.use_llm)
            events.put(
                _step_event(
                    order=0,
                    step_id="load_index",
                    label="Nạp index",
                    detail="Snapshot đã sẵn sàng, engine dùng lại cache nếu snapshot chưa đổi.",
                    duration_ms=max(0, int((time.perf_counter() - load_started) * 1000)),
                    data={"snapshot": cache.config.snapshot_path.name, "use_llm": bool(request.use_llm or cache.config.use_llm)},
                )
            )
            outcome["response"] = engine.handle_query(
                request.question,
                mode=_engine_mode(request.mode),
                thread_id=request.thread_id,
                scope=_scope_payload(request.scope, include_filters=request.mode == "selected_channel"),
                on_step=lambda step: events.put(step.to_dict()),
            )
        except Exception as exc:
            outcome["error"] = str(exc)
        finally:
            events.put(None)

    worker = threading.Thread(target=run_engine, daemon=True)
    worker.start()

    while True:
        step = events.get()
        if step is None:
            break
        yield _sse("step", step)

    worker.join()

    if "error" in outcome:
        yield _sse("error", {"message": outcome["error"]})
        return

    payload = outcome["response"].to_dict()
    payload["metrics"] = _with_runtime_metrics(payload.get("metrics") or {}, started, request.question, payload.get("answer", ""))

    for token in _answer_tokens(str(payload.get("answer") or "")):
        yield _sse("token", {"text": token})
        time.sleep(0.015)

    yield _sse("final", payload)


def _step_event(
    *,
    order: int,
    step_id: str,
    label: str,
    detail: str,
    duration_ms: int,
    status: str = "ok",
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "order": order,
        "step_id": step_id,
        "label": label,
        "status": status,
        "detail": detail,
        "duration_ms": duration_ms,
        "data": data or {},
    }


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _answer_tokens(answer: str) -> list[str]:
    parts = answer.split(" ")
    return [part + (" " if index < len(parts) - 1 else "") for index, part in enumerate(parts)]


def _optional_generator(use_llm: bool) -> OpenAICompatibleGenerator | None:
    if not use_llm:
        return None
    try:
        return OpenAICompatibleGenerator.from_env()
    except LLMGenerationError:
        return None


def _default_scope_path() -> Path | None:
    local = Path("data/discord_scope.local.json")
    if local.exists():
        return local
    example = Path("data/discord_scope.example.json")
    return example if example.exists() else None


def _engine_mode(mode: str) -> str:
    if mode in {"auto", "official", "selected_channel"}:
        return mode
    if mode == "sharing":
        return "auto"
    return "auto"


def _scope_payload(scope: ScopePayload | None, *, include_filters: bool) -> dict[str, Any]:
    if scope is None:
        return {}
    payload = scope.model_dump()
    if include_filters:
        return payload
    return {"channel_ids": payload.get("channel_ids") or [], "thread_id": payload.get("thread_id")}


def _snapshot_stats(path: Path) -> dict[str, int]:
    documents = load_documents(path)
    chunks = chunk_documents(documents)
    return {"documents": len(documents), "chunks": len(chunks)}


def _last_synced(path: Path) -> str:
    try:
        return time.strftime("%d/%m/%Y %H:%M", time.localtime(path.stat().st_mtime))
    except OSError:
        return "Never"


def _with_runtime_metrics(metrics: dict[str, Any], started: float, query: str, answer: str) -> dict[str, Any]:
    total_ms = max(1, int((time.perf_counter() - started) * 1000))
    input_tokens = max(1, len(query.split()))
    output_tokens = max(0, len(str(answer).split()))
    metrics.setdefault("input_tokens", input_tokens)
    metrics.setdefault("output_tokens", output_tokens)
    metrics.setdefault("estimated_cost_usd", round((input_tokens * 0.00000015) + (output_tokens * 0.0000006), 6))
    metrics.setdefault("retrieval_latency_ms", total_ms)
    metrics.setdefault("generation_latency_ms", 0)
    metrics["total_latency_ms"] = total_ms
    metrics.setdefault("sync_status", "fresh")
    return metrics


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.api:app", host="127.0.0.1", port=int(os.getenv("API_PORT", "8000")), reload=False)
