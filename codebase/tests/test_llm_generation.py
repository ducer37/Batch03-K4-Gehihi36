from __future__ import annotations

import unittest
from pathlib import Path

from src.core.schemas import QueryAnalysis, RetrievedChunk
from src.engine import RagEngine
from src.retrieval.embeddings import HashingEmbeddingModel
from src.retrieval.hybrid import HybridRetriever


SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "discord_snapshot_sample.json"


class ValidFakeGenerator:
    def generate(self, analysis: QueryAnalysis, chunks: list[RetrievedChunk]) -> dict:
        chunk = chunks[0].chunk
        return {
            "answer": f"Deadline nộp AI Spec là 23:59 ngày 1. [source: {chunk.chunk_id}]",
            "citations": [
                {
                    "source_id": chunk.source_id,
                    "chunk_id": chunk.chunk_id,
                    "chunk_kind": chunk.chunk_kind,
                    "authority": chunk.authority,
                    "title": chunk.title,
                    "discord_deep_link": chunk.discord_deep_link,
                    "external_urls": [],
                }
            ],
        }


class FabricatingFakeGenerator:
    def generate(self, analysis: QueryAnalysis, chunks: list[RetrievedChunk]) -> dict:
        chunk = chunks[0].chunk
        return {
            "answer": f"Deadline nộp AI Spec là 23:59 ngày 1. Link: https://fabricated.example.com [source: {chunk.chunk_id}]",
            "citations": [
                {
                    "source_id": chunk.source_id,
                    "chunk_id": chunk.chunk_id,
                    "chunk_kind": chunk.chunk_kind,
                    "authority": chunk.authority,
                    "title": chunk.title,
                    "discord_deep_link": chunk.discord_deep_link,
                    "external_urls": [],
                }
            ],
        }


class LLMGenerationTest(unittest.TestCase):
    def _engine(self, generator) -> RagEngine:
        retriever = HybridRetriever.from_snapshot(SNAPSHOT, embedding_model=HashingEmbeddingModel())
        return RagEngine(retriever, grounded_generator=generator)

    def test_engine_uses_valid_llm_payload(self) -> None:
        response = self._engine(ValidFakeGenerator()).handle_query("Deadline nộp AI Spec là khi nào?")

        self.assertEqual(response.decision, "ANSWER")
        self.assertIn("Deadline nộp AI Spec là 23:59", response.answer)
        self.assertEqual(response.citations[0]["source_id"], "D001")

    def test_citation_verifier_blocks_fabricated_llm_url(self) -> None:
        response = self._engine(FabricatingFakeGenerator()).handle_query("Deadline nộp AI Spec là khi nào?")

        self.assertEqual(response.decision, "ABSTAIN")
        self.assertEqual(response.reason_code, "CITATION_VERIFICATION_FAILED")


if __name__ == "__main__":
    unittest.main()
