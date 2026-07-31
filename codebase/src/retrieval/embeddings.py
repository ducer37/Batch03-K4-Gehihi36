from __future__ import annotations

import hashlib
import json
import math
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Literal, Protocol

from ..core.schemas import Chunk
from ..core.text_utils import tokenize


EmbeddingProvider = Literal["openai", "sentence-transformers", "hashing-test"]
DEFAULT_OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
DEFAULT_OPENAI_EMBEDDING_DIMENSION = 1536
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


class EmbeddingModel(Protocol):
    dimension: int

    def encode(self, texts: list[str], *, is_query: bool = False) -> list[list[float]]:
        ...


@dataclass(slots=True)
class OpenAIEmbeddingConfig:
    api_key: str
    model: str = DEFAULT_OPENAI_EMBEDDING_MODEL
    base_url: str = DEFAULT_OPENAI_BASE_URL
    dimension: int = DEFAULT_OPENAI_EMBEDDING_DIMENSION
    timeout_seconds: int = 45

    @classmethod
    def from_env(cls) -> "OpenAIEmbeddingConfig":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI embeddings.")
        return cls(
            api_key=api_key,
            model=os.getenv("OPENAI_EMBEDDING_MODEL", DEFAULT_OPENAI_EMBEDDING_MODEL),
            base_url=os.getenv("OPENAI_BASE_URL", DEFAULT_OPENAI_BASE_URL).rstrip("/"),
            dimension=int(os.getenv("OPENAI_EMBEDDING_DIMENSION", str(DEFAULT_OPENAI_EMBEDDING_DIMENSION))),
            timeout_seconds=int(os.getenv("OPENAI_TIMEOUT_SECONDS", "45")),
        )


class OpenAIEmbeddingModel:
    def __init__(self, config: OpenAIEmbeddingConfig) -> None:
        self.config = config
        self.dimension = config.dimension

    @classmethod
    def from_env(cls) -> "OpenAIEmbeddingModel":
        return cls(OpenAIEmbeddingConfig.from_env())

    def encode(self, texts: list[str], *, is_query: bool = False) -> list[list[float]]:
        if not texts:
            return []
        body = {"model": self.config.model, "input": texts}
        request = urllib.request.Request(
            f"{self.config.base_url}/embeddings",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                response_data = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"OpenAI embedding request failed: {exc}") from exc
        vectors = [item["embedding"] for item in sorted(response_data["data"], key=lambda item: item["index"])]
        if vectors:
            self.dimension = len(vectors[0])
        return [_normalize(list(map(float, vector))) for vector in vectors]


class SentenceTransformerEmbeddingModel:
    def __init__(self, model_name: str = "intfloat/multilingual-e5-base") -> None:
        from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.dimension = int(self.model.get_sentence_embedding_dimension())

    def encode(self, texts: list[str], *, is_query: bool = False) -> list[list[float]]:
        prefix = "query: " if is_query else ""
        prepared = [text if text.startswith(("query: ", "passage: ")) else f"{prefix}{text}" for text in texts]
        vectors = self.model.encode(prepared, normalize_embeddings=True)
        return [list(map(float, vector)) for vector in vectors]


class HashingEmbeddingModel:
    """Deterministic test-only embedding. Do not use for demo/deploy quality."""

    def __init__(self, dimension: int = 512) -> None:
        self.dimension = dimension

    def encode(self, texts: list[str], *, is_query: bool = False) -> list[list[float]]:
        return [self._encode_one(text) for text in texts]

    def _encode_one(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for token in tokenize(text):
            digest = hashlib.md5(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        return _normalize(vector)


class DenseIndex:
    def __init__(self, chunks: list[Chunk], model: EmbeddingModel) -> None:
        self.chunks = chunks
        self.model = model
        self.vectors = model.encode([chunk.embedding_text for chunk in chunks], is_query=False)

    def search(self, query: str, top_k: int = 20, candidates: list[int] | None = None) -> list[tuple[int, float]]:
        if not self.chunks:
            return []
        query_vector = self.model.encode([f"query: {query}"], is_query=True)[0]
        candidate_indices = candidates if candidates is not None else list(range(len(self.chunks)))
        scored = [(index, _dot(query_vector, self.vectors[index])) for index in candidate_indices]
        scored = [(index, score) for index, score in scored if score > 0]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]


def create_embedding_model(provider: EmbeddingProvider = "openai") -> EmbeddingModel:
    if provider == "openai":
        return OpenAIEmbeddingModel.from_env()
    if provider == "sentence-transformers":
        return SentenceTransformerEmbeddingModel()
    if provider == "hashing-test":
        return HashingEmbeddingModel()
    raise ValueError(f"Unsupported embedding provider: {provider}")


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def _dot(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right))
