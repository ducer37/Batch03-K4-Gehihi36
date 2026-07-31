from __future__ import annotations

from typing import Protocol

from ..core.schemas import QueryAnalysis, RetrievedChunk


class GroundedGenerator(Protocol):
    """Future adapter for LLM-based answer generation."""

    def generate(self, analysis: QueryAnalysis, chunks: list[RetrievedChunk]) -> dict:
        ...


class LLMGenerationError(RuntimeError):
    """Raised when an LLM adapter cannot produce a valid grounded payload."""
