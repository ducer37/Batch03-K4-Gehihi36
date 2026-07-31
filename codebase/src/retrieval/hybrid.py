from __future__ import annotations

from collections import defaultdict
import os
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
        )
        candidate_indices = self._candidate_indices(filters)
        dense_results = self.dense.search(query, top_k=config.dense_top_k, candidates=candidate_indices)
        lexical_results = self.lexical.search(query, top_k=config.lexical_top_k, candidates=candidate_indices)
        fused = self._rrf(dense_results, lexical_results, filters, config)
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
            indices.append(index)
        return indices

    def _rrf(
        self,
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
