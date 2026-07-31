from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core.env import load_dotenv_if_available
from .core.scope import ScopeRegistry
from .core.step_trace import render_step
from .engine import RagEngine
from .llm.interfaces import LLMGenerationError
from .llm.openai_compatible import OpenAICompatibleGenerator
from .retrieval.embeddings import EmbeddingProvider, create_embedding_model
from .retrieval.hybrid import HybridRetriever, VectorStoreProvider


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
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
    parser.add_argument(
        "--mode",
        choices=["auto", "official", "sharing", "selected_channel"],
        default="auto",
        help="Route override for the AI core.",
    )
    parser.add_argument("--course", help="Optional scope hint, for example K3 or K4.")
    parser.add_argument("--category", help="Optional scope hint, for example ly_thuyet or thuc_hanh.")
    parser.add_argument("--forum-channel-name", help="Optional Discord forum channel name, for example Ly thuyet.")
    parser.add_argument("--class-name", help="Optional forum post/class name, for example AI01.")
    parser.add_argument("--class-type", help="Deprecated alias for --category.")
    parser.add_argument("--channel-id", action="append", dest="channel_ids", help="Allowed channel id to restrict search.")
    parser.add_argument("--thread-id", help="Specific thread id for thread summary/follow-up.")
    parser.add_argument("--scope-config", help="Optional JSON file with allowed Discord scopes/channels.")
    parser.add_argument(
        "--no-steps",
        action="store_true",
        help="Hide the live pipeline timeline and print only the JSON response.",
    )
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

    engine = RagEngine(
        retriever,
        trace_path=args.trace,
        grounded_generator=generator,
        scope_registry=ScopeRegistry.from_file(args.scope_config),
    )
    scope = {
        "course": args.course,
        "category": args.category or args.class_type,
        "forum_channel_name": args.forum_channel_name,
        "class_name": args.class_name,
        "channel_ids": args.channel_ids or [],
        "thread_id": args.thread_id,
    }
    show_steps = not args.no_steps
    if show_steps:
        print(f"Pipeline: {args.query}", file=sys.stderr)

    def print_step(step) -> None:
        for line in render_step(step.to_dict()):
            print(line, file=sys.stderr, flush=True)

    response = engine.handle_query(
        args.query,
        mode=args.mode,
        scope=scope,
        thread_id=args.thread_id,
        on_step=print_step if show_steps else None,
    )
    if show_steps:
        print("", file=sys.stderr)
    print(json.dumps(response.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
