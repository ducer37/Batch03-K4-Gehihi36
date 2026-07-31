from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core.env import load_dotenv_if_available
from .engine import RagEngine
from .llm.interfaces import LLMGenerationError
from .llm.openai_compatible import OpenAICompatibleGenerator
from .retrieval.embeddings import EmbeddingProvider, create_embedding_model
from .retrieval.hybrid import HybridRetriever, VectorStoreProvider


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv_if_available()

    parser = argparse.ArgumentParser(description="Run AI Engine policy layer over the deterministic RAG core.")
    parser.add_argument("query")
    parser.add_argument("--snapshot", default="data/discord_snapshot_sample.json")
    parser.add_argument("--trace", default="traces/rag_engine.jsonl")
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
    parser.add_argument("--use-llm", action="store_true", help="Use OPENAI-compatible LLM generation.")
    args = parser.parse_args()

    embedding_provider: EmbeddingProvider = "hashing-test" if args.local_embeddings else args.embedding_provider
    vector_store: VectorStoreProvider = "memory" if embedding_provider == "hashing-test" else args.vector_store
    model = create_embedding_model(embedding_provider)
    retriever = HybridRetriever.from_snapshot(
        Path(args.snapshot),
        embedding_model=model,
        vector_store=vector_store,
    )
    try:
        generator = OpenAICompatibleGenerator.from_env() if args.use_llm else None
    except LLMGenerationError as exc:
        raise SystemExit(f"Cannot enable --use-llm: {exc}") from exc

    engine = RagEngine(retriever, trace_path=args.trace, grounded_generator=generator)
    response = engine.handle_query(args.query)
    print(json.dumps(response.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
