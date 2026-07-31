from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from .core.env import load_dotenv_if_available
from .engine import RagEngine
from .llm.interfaces import LLMGenerationError
from .llm.openai_compatible import OpenAICompatibleGenerator
from .retrieval.embeddings import EmbeddingProvider, create_embedding_model
from .retrieval.hybrid import HybridRetriever, VectorStoreProvider


FIELDNAMES = [
    "case_id",
    "actual_decision",
    "retrieved_top3",
    "answer_summary",
    "pass_decision",
    "pass_hit3",
    "pass_citation",
    "pass_groundedness",
    "notes",
]


def main() -> None:
    load_dotenv_if_available()

    parser = argparse.ArgumentParser(description="Run golden set through the AI Engine.")
    parser.add_argument("--golden", default="../eval/golden_set.csv")
    parser.add_argument("--output", default="../eval/run_01_results.csv")
    parser.add_argument("--snapshot", default="data/discord_snapshot_sample.json")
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
    parser.add_argument("--use-llm", action="store_true")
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

    engine = RagEngine(retriever, grounded_generator=generator)
    rows = _read_csv(Path(args.golden))
    results = [_run_case(engine, row) for row in rows]
    if args.output == "-":
        _write_csv_stdout(results)
    else:
        output_path = _write_csv(Path(args.output), results)
        print(f"Wrote {len(results)} eval rows to {output_path}")


def _run_case(engine: RagEngine, row: dict[str, str]) -> dict[str, str]:
    response = engine.handle_query(row["input"])
    expected_decision = (row.get("expected_decision") or "").upper()
    expected_sources = _split_sources(row.get("expected_source_ids", ""))
    retrieved_top3 = [result["source_id"] for result in response.results[:3]]
    citation_sources = [citation.get("source_id") for citation in response.citations]

    return {
        "case_id": row["case_id"],
        "actual_decision": response.decision.lower(),
        "retrieved_top3": "|".join(retrieved_top3),
        "answer_summary": response.answer[:240].replace("\n", " "),
        "pass_decision": str(response.decision == expected_decision),
        "pass_hit3": _pass_hit3(expected_sources, retrieved_top3),
        "pass_citation": _pass_citation(expected_decision, expected_sources, citation_sources),
        "pass_groundedness": str(response.decision != "ANSWER" or bool(response.citations)),
        "notes": response.reason_code or "",
    }


def _split_sources(value: str) -> list[str]:
    return [part.strip() for part in value.replace(";", "|").split("|") if part.strip()]


def _pass_hit3(expected_sources: list[str], retrieved_sources: list[str]) -> str:
    if not expected_sources:
        return "N/A"
    return str(any(source in retrieved_sources for source in expected_sources))


def _pass_citation(expected_decision: str, expected_sources: list[str], citation_sources: list[str]) -> str:
    if expected_decision != "ANSWER":
        return "N/A"
    if not expected_sources:
        return str(bool(citation_sources))
    return str(any(source in citation_sources for source in expected_sources))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _write_csv(path: Path, rows: list[dict[str, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _write_csv_once(path, rows)
        return path
    except OSError:
        fallback = path.with_name(f"{path.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{path.suffix}")
        _write_csv_once(fallback, rows)
        print(f"Output file was locked; wrote fallback eval results to {fallback}")
        return fallback


def _write_csv_once(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def _write_csv_stdout(rows: list[dict[str, str]]) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="")
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
