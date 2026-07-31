from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core.env import load_dotenv_if_available
from .retrieval.embeddings import EmbeddingProvider, create_embedding_model
from .retrieval.hybrid import HybridRetriever, VectorStoreProvider


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv_if_available()

    parser = argparse.ArgumentParser(description="Run deterministic RAG retrieval over a Discord snapshot.")
    parser.add_argument("query", help="Natural-language query to retrieve against.")
    parser.add_argument("--snapshot", default="data/discord_snapshot_sample.json", help="Path to snapshot JSON.")
    parser.add_argument("--required-authority", choices=["official", "community"], default=None)
    parser.add_argument("--preferred-authority", choices=["official", "community"], default=None)
    parser.add_argument("--source-kind", choices=["announcement", "sharing_thread"], default=None)
    parser.add_argument("--thread-id", default=None)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--full", action="store_true", help="Print full chunk payload including embedding/display text.")
    parser.add_argument(
        "--embedding-provider",
        choices=["openai", "sentence-transformers", "hashing-test"],
        default="openai",
        help="Embedding backend. Use openai for demo/deploy, hashing-test for offline tests.",
    )
    parser.add_argument(
        "--vector-store",
        choices=["auto", "memory", "qdrant"],
        default="auto",
        help="Dense vector store. auto uses Qdrant when QDRANT_URL is set, otherwise memory.",
    )
    parser.add_argument(
        "--local-embeddings",
        action="store_true",
        help="Deprecated alias for --embedding-provider hashing-test.",
    )
    args = parser.parse_args()

    embedding_provider: EmbeddingProvider = "hashing-test" if args.local_embeddings else args.embedding_provider
    vector_store: VectorStoreProvider = "memory" if embedding_provider == "hashing-test" else args.vector_store
    model = create_embedding_model(embedding_provider)
    retriever = HybridRetriever.from_snapshot(Path(args.snapshot), embedding_model=model, vector_store=vector_store)
    results = retriever.retrieve(
        args.query,
        required_authority=args.required_authority,
        preferred_authority=args.preferred_authority,
        source_kind=args.source_kind,
        thread_id=args.thread_id,
        context_top_k=args.top_k,
    )
    print(
        json.dumps(
            {
                "query": args.query,
                "embedding_provider": embedding_provider,
                "embedding_dimension": model.dimension,
                "vector_store": retriever.vector_store,
                "results": [result.to_dict() if args.full else _compact_result(result) for result in results],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _compact_result(result) -> dict:
    chunk = result.chunk
    return {
        "rank": result.fused_rank,
        "source_id": chunk.source_id,
        "chunk_id": chunk.chunk_id,
        "chunk_kind": chunk.chunk_kind,
        "authority": chunk.authority,
        "title": chunk.title,
        "excerpt": _excerpt(chunk.display_text),
        "discord_deep_link": chunk.discord_deep_link,
        "external_urls": chunk.external_urls,
        "score": result.score,
        "dense_rank": result.dense_rank,
        "lexical_rank": result.lexical_rank,
    }


def _excerpt(text: str, limit: int = 220) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[: limit - 3].rstrip()}..."


if __name__ == "__main__":
    main()
