from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .schemas import EngineResponse, QueryAnalysis, RetrievedChunk


class TraceLogger:
    def __init__(self, trace_path: str | Path | None = None) -> None:
        self.trace_path = Path(trace_path) if trace_path else None

    def write(
        self,
        query: str,
        analysis: QueryAnalysis,
        retrieved: list[RetrievedChunk],
        response: EngineResponse,
        *,
        verification: Any | None = None,
    ) -> None:
        if self.trace_path is None:
            return
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "query": query,
            "intent": analysis.intent,
            "required_authority": analysis.required_authority,
            "preferred_authority": analysis.preferred_authority,
            "retrieved_sources": [item.chunk.chunk_id for item in retrieved],
            "selected_sources": [citation.get("chunk_id") for citation in response.citations],
            "final_decision": response.decision,
            "reason_code": response.reason_code,
            "citation_valid": getattr(verification, "valid", None),
            "verified_urls": getattr(verification, "verified_urls", []),
            "verified_dates": getattr(verification, "verified_dates", []),
            "steps": response.steps,
        }
        try:
            with self.trace_path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            # Trace logging must never break the user-facing answer path.
            return
