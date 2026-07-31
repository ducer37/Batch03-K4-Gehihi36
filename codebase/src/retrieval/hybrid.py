from __future__ import annotations

from collections import defaultdict
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ..core.schemas import Chunk, RetrievedChunk
from ..ingestion.chunking import chunk_documents
from ..ingestion.loader import load_documents
from .embeddings import DenseIndex, EmbeddingModel, create_embedding_model
from .lexical import BM25Index
from .qdrant_store import QdrantDenseIndex


VectorStoreProvider = Literal["auto", "memory", "qdrant"]


@dataclass(slots=True)
class RetrievalFilters:
    required_authority: str | None = None
    preferred_authority: str | None = None
    source_kind: str | None = None
    thread_id: str | None = None
    channel_ids: list[str] | None = None
    scope_filters: dict[str, str] | None = None


@dataclass(slots=True)
class RetrievalConfig:
    dense_top_k: int = 20
    lexical_top_k: int = 20
    fused_top_k: int = 12
    context_top_k: int = 5
    max_chunks_per_thread: int = 3
    rrf_k: int = 60
    preferred_authority_boost: float = 1.12


class HybridRetriever:
    def __init__(
        self,
        chunks: list[Chunk],
        embedding_model: EmbeddingModel | None = None,
        *,
        vector_store: VectorStoreProvider = "auto",
    ) -> None:
        self.chunks = chunks
        self.embedding_model = embedding_model or create_embedding_model()
        self.vector_store = resolve_vector_store(vector_store)
        self.lexical = BM25Index(chunks)
        self.dense = (
            QdrantDenseIndex.from_env(chunks, self.embedding_model)
            if self.vector_store == "qdrant"
            else DenseIndex(chunks, self.embedding_model)
        )

    @classmethod
    def from_snapshot(
        cls,
        path: str | Path,
        embedding_model: EmbeddingModel | None = None,
        *,
        vector_store: VectorStoreProvider = "auto",
    ) -> "HybridRetriever":
        documents = load_documents(path)
        chunks = chunk_documents(documents)
        return cls(chunks, embedding_model=embedding_model, vector_store=vector_store)

    def retrieve(
        self,
        query: str,
        *,
        required_authority: str | None = None,
        preferred_authority: str | None = None,
        source_kind: str | None = None,
        thread_id: str | None = None,
        channel_ids: list[str] | None = None,
        scope_filters: dict[str, str] | None = None,
        dense_top_k: int = 20,
        lexical_top_k: int = 20,
        fused_top_k: int = 12,
        context_top_k: int = 5,
        max_chunks_per_thread: int = 3,
    ) -> list[RetrievedChunk]:
        config = RetrievalConfig(
            dense_top_k=dense_top_k,
            lexical_top_k=lexical_top_k,
            fused_top_k=fused_top_k,
            context_top_k=context_top_k,
            max_chunks_per_thread=max_chunks_per_thread,
        )
        return self.retrieve_with_config(
            query,
            filters=RetrievalFilters(
                required_authority=required_authority,
                preferred_authority=preferred_authority,
                source_kind=source_kind,
                thread_id=thread_id,
                channel_ids=channel_ids,
                scope_filters=scope_filters,
            ),
            config=config,
        )

    def retrieve_with_config(
        self,
        query: str,
        *,
        filters: RetrievalFilters | None = None,
        config: RetrievalConfig | None = None,
    ) -> list[RetrievedChunk]:
        filters = filters or RetrievalFilters()
        config = config or RetrievalConfig()
        filters = RetrievalFilters(
            required_authority=filters.required_authority,
            preferred_authority=filters.preferred_authority,
            source_kind=filters.source_kind,
            thread_id=filters.thread_id,
            channel_ids=list(filters.channel_ids or []),
            scope_filters=dict(filters.scope_filters or {}),
        )
        candidate_indices = self._candidate_indices(filters)
        dense_results = self.dense.search(query, top_k=config.dense_top_k, candidates=candidate_indices)
        lexical_results = self.lexical.search(query, top_k=config.lexical_top_k, candidates=candidate_indices)
        fused = self._rrf(query, dense_results, lexical_results, filters, config)
        limited = self._limit_per_group(fused[: config.fused_top_k], max_chunks_per_thread=config.max_chunks_per_thread)
        return limited[: config.context_top_k]

    def _candidate_indices(self, filters: RetrievalFilters) -> list[int]:
        indices: list[int] = []
        for index, chunk in enumerate(self.chunks):
            source_kind = chunk.metadata.get("source_kind")
            if filters.required_authority and chunk.authority != filters.required_authority:
                continue
            if filters.source_kind and source_kind != filters.source_kind:
                continue
            if filters.thread_id and chunk.thread_id != filters.thread_id:
                continue
            if filters.channel_ids and chunk.channel_id not in filters.channel_ids:
                continue
            if filters.scope_filters and not _matches_scope_filters(chunk, filters.scope_filters):
                continue
            indices.append(index)
        return indices

    def _rrf(
        self,
        query: str,
        dense_results: list[tuple[int, float]],
        lexical_results: list[tuple[int, float]],
        filters: RetrievalFilters,
        config: RetrievalConfig,
    ) -> list[RetrievedChunk]:
        scores: dict[int, float] = defaultdict(float)
        dense_ranks: dict[int, int] = {}
        lexical_ranks: dict[int, int] = {}

        for rank, (index, _score) in enumerate(dense_results, start=1):
            scores[index] += 1.0 / (config.rrf_k + rank)
            dense_ranks[index] = rank
        for rank, (index, _score) in enumerate(lexical_results, start=1):
            scores[index] += 1.0 / (config.rrf_k + rank)
            lexical_ranks[index] = rank

        if filters.preferred_authority:
            for index in list(scores):
                if self.chunks[index].authority == filters.preferred_authority:
                    scores[index] *= config.preferred_authority_boost

        for index in list(scores):
            scores[index] += _exact_event_boost(query, self.chunks[index])

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        results: list[RetrievedChunk] = []
        for fused_rank, (index, score) in enumerate(ranked, start=1):
            results.append(
                RetrievedChunk(
                    chunk=self.chunks[index],
                    score=score,
                    dense_rank=dense_ranks.get(index),
                    lexical_rank=lexical_ranks.get(index),
                    fused_rank=fused_rank,
                )
            )
        return results

    @staticmethod
    def _limit_per_group(results: list[RetrievedChunk], max_chunks_per_thread: int) -> list[RetrievedChunk]:
        counts: dict[str, int] = defaultdict(int)
        limited: list[RetrievedChunk] = []
        for result in results:
            key = result.chunk.group_key()
            if counts[key] >= max_chunks_per_thread:
                continue
            counts[key] += 1
            limited.append(result)
        return limited


def resolve_vector_store(provider: VectorStoreProvider) -> Literal["memory", "qdrant"]:
    if provider == "auto":
        return "qdrant" if os.getenv("QDRANT_URL") else "memory"
    return provider


def _exact_event_boost(query: str, chunk: Chunk) -> float:
    normalized_query = _normalize_event_text(query)
    normalized_text = _normalize_event_text(f"{chunk.title}\n{chunk.display_text}")
    boost = 0.0

    for event_name in ("workshop", "ws"):
        for number in _event_numbers(normalized_query, event_name):
            if _contains_event_number(normalized_text, event_name, number):
                boost += 0.05

    for event_name in ("office hours", "office hour", "oh"):
        for number in _event_numbers(normalized_query, event_name):
            if _contains_event_number(normalized_text, event_name, number):
                boost += 0.05

    if "mentor duty" in normalized_query and "mentor duty" in normalized_text:
        boost += 0.04

    return boost


def _normalize_event_text(text: str) -> str:
    normalized = text.lower()
    normalized = re.sub(r"[\W_]+", " ", normalized, flags=re.UNICODE)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _event_numbers(text: str, event_name: str) -> set[int]:
    numbers = set()
    pattern = rf"\b{re.escape(event_name)}\s*0*(\d+)\b"
    for match in re.finditer(pattern, text):
        numbers.add(int(match.group(1)))
    return numbers


def _contains_event_number(text: str, event_name: str, number: int) -> bool:
    pattern = rf"\b{re.escape(event_name)}\s*0*{number}\b"
    return re.search(pattern, text) is not None


def _matches_scope_filters(chunk: Chunk, scope_filters: dict[str, str]) -> bool:
    metadata = chunk.metadata or {}
    for key, expected in scope_filters.items():
        if key == "guild_id":
            actual = chunk.guild_id
        elif key == "forum_channel_id":
            actual = metadata.get("forum_channel_id") or chunk.channel_id
        elif key == "forum_channel_name":
            actual = metadata.get("forum_channel_name") or metadata.get("channel")
        else:
            actual = metadata.get(key)
        if actual is None or str(actual) != expected:
            return False
    return True
