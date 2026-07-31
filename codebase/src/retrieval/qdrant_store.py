from __future__ import annotations

import os
from dataclasses import dataclass

from ..core.schemas import Chunk
from .embeddings import EmbeddingModel
from .qdrant_http import QdrantHttpClient, QdrantRequestError


@dataclass(slots=True)
class QdrantConfig:
    url: str
    api_key: str | None
    collection: str
    vector_size: int
    distance: str = "Cosine"
    timeout_seconds: int = 45

    @classmethod
    def from_env(cls, *, vector_size: int) -> "QdrantConfig":
        url = os.getenv("QDRANT_URL")
        if not url:
            raise RuntimeError("QDRANT_URL is required for Qdrant vector store.")
        return cls(
            url=url.rstrip("/"),
            api_key=os.getenv("QDRANT_API_KEY"),
            collection=os.getenv("QDRANT_COLLECTION", "discord_knowledge_chunks"),
            vector_size=int(os.getenv("QDRANT_VECTOR_SIZE", str(vector_size))),
            distance=os.getenv("QDRANT_DISTANCE", "Cosine"),
            timeout_seconds=int(os.getenv("QDRANT_TIMEOUT_SECONDS", "45")),
        )


class QdrantDenseIndex:
    def __init__(self, chunks: list[Chunk], model: EmbeddingModel, config: QdrantConfig) -> None:
        self.chunks = chunks
        self.model = model
        self.config = config
        self.http = QdrantHttpClient(config.url, config.api_key, config.timeout_seconds)
        self.vectors = model.encode([chunk.embedding_text for chunk in chunks], is_query=False)
        if self.vectors:
            self.config.vector_size = len(self.vectors[0])
        self._ensure_collection()
        self._ensure_payload_indexes()
        self._upsert_chunks()

    @classmethod
    def from_env(cls, chunks: list[Chunk], model: EmbeddingModel) -> "QdrantDenseIndex":
        return cls(chunks, model, QdrantConfig.from_env(vector_size=model.dimension))

    def search(self, query: str, top_k: int = 20, candidates: list[int] | None = None) -> list[tuple[int, float]]:
        if not self.chunks:
            return []
        if candidates is not None and not candidates:
            return []
        query_vector = self.model.encode([f"query: {query}"], is_query=True)[0]
        must = []
        if candidates is not None and len(candidates) < len(self.chunks):
            must.append({"key": "chunk_index_internal", "match": {"any": candidates}})
        body = {
            "vector": query_vector,
            "limit": top_k,
            "with_payload": True,
            "filter": {"must": must} if must else None,
        }
        if body["filter"] is None:
            del body["filter"]
        data = self._request("POST", f"/collections/{self.config.collection}/points/search", body)
        results = []
        for point in data.get("result", []):
            payload = point.get("payload") or {}
            index = payload.get("chunk_index_internal")
            if isinstance(index, int):
                results.append((index, float(point.get("score", 0.0))))
        return results

    def _ensure_collection(self) -> None:
        try:
            existing = self._request("GET", f"/collections/{self.config.collection}")
            vector_size = _extract_vector_size(existing)
            if vector_size and vector_size != self.config.vector_size:
                raise RuntimeError(
                    "Qdrant collection vector size mismatch: "
                    f"expected {self.config.vector_size}, found {vector_size}. "
                    "Use a new QDRANT_COLLECTION or recreate the collection."
            )
            return
        except QdrantRequestError as exc:
            if exc.status_code != 404:
                raise

        body = {
            "vectors": {
                "size": self.config.vector_size,
                "distance": self.config.distance,
            }
        }
        self._request("PUT", f"/collections/{self.config.collection}", body)

    def _ensure_payload_indexes(self) -> None:
        collection = self._request("GET", f"/collections/{self.config.collection}")
        payload_schema = (collection.get("result") or {}).get("payload_schema") or {}
        if "chunk_index_internal" not in payload_schema:
            self._request(
                "PUT",
                f"/collections/{self.config.collection}/index",
                {"field_name": "chunk_index_internal", "field_schema": "integer"},
            )

    def _upsert_chunks(self) -> None:
        if not self.chunks:
            return
        points = []
        for index, (chunk, vector) in enumerate(zip(self.chunks, self.vectors)):
            points.append(
                {
                    "id": index + 1,
                    "vector": vector,
                    "payload": _chunk_payload(index, chunk),
                }
            )
        self._request("PUT", f"/collections/{self.config.collection}/points?wait=true", {"points": points})

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        return self.http.request(method, path, body)


def _extract_vector_size(collection_response: dict) -> int | None:
    config = ((collection_response.get("result") or {}).get("config") or {}).get("params") or {}
    vectors = config.get("vectors")
    if isinstance(vectors, dict):
        size = vectors.get("size")
        if isinstance(size, int):
            return size
        if vectors:
            first_vector = next(iter(vectors.values()))
            if isinstance(first_vector, dict) and isinstance(first_vector.get("size"), int):
                return first_vector["size"]
    return None


def _chunk_payload(index: int, chunk: Chunk) -> dict:
    metadata = chunk.metadata or {}
    payload = {
        "chunk_index_internal": index,
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "source_kind": metadata.get("source_kind"),
        "authority": chunk.authority,
        "chunk_kind": chunk.chunk_kind,
        "title": chunk.title,
        "excerpt": _excerpt(chunk.display_text),
        "guild_id": chunk.guild_id,
        "channel_id": chunk.channel_id,
        "thread_id": chunk.thread_id,
        "message_id": chunk.message_id,
        "parent_message_id": chunk.parent_message_id,
        "discord_deep_link": chunk.discord_deep_link,
        "external_urls": list(chunk.external_urls or []),
        "created_at": chunk.created_at,
        "course": metadata.get("course"),
        "category": metadata.get("category"),
        "forum_channel_id": metadata.get("forum_channel_id"),
        "forum_channel_name": metadata.get("forum_channel_name"),
        "class_name": metadata.get("class_name"),
        "synced_at": metadata.get("synced_at"),
        "content_hash": metadata.get("content_hash"),
    }
    return {key: value for key, value in payload.items() if value is not None and value != ""}


def _excerpt(text: str, max_length: int = 420) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= max_length:
        return compact
    return compact[: max_length - 3].rstrip() + "..."
