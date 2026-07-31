from __future__ import annotations

import unittest
from pathlib import Path

from src.engine import RagEngine
from src.retrieval.embeddings import HashingEmbeddingModel
from src.retrieval.hybrid import HybridRetriever


SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "discord_snapshot_sample.json"


class EnginePolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        retriever = HybridRetriever.from_snapshot(SNAPSHOT, embedding_model=HashingEmbeddingModel())
        cls.engine = RagEngine(retriever)

    def test_deadline_from_official_answers(self) -> None:
        response = self.engine.handle_query("Deadline nộp AI Spec là khi nào?")

        self.assertEqual(response.decision, "ANSWER")
        self.assertEqual(response.citations[0]["authority"], "official")
        self.assertEqual(response.citations[0]["source_id"], "D001")

    def test_sharing_thread_answers_with_community_source(self) -> None:
        response = self.engine.handle_query("Có thread nào chia sẻ về prompt guardrail không?")

        self.assertEqual(response.decision, "ANSWER")
        self.assertEqual(response.citations[0]["authority"], "community")
        self.assertEqual(response.citations[0]["source_id"], "D002")

    def test_ambiguous_query_clarifies(self) -> None:
        response = self.engine.handle_query("Cái bài agent hôm trước đâu?")

        self.assertEqual(response.decision, "CLARIFY")
        self.assertEqual(response.reason_code, "AMBIGUOUS_QUERY")

    def test_unbacked_official_question_abstains(self) -> None:
        response = self.engine.handle_query("Lịch thi cuối khóa ngày nào?")

        self.assertEqual(response.decision, "ABSTAIN")
        self.assertIn(response.reason_code, {"INSUFFICIENT_EVIDENCE", "NO_RELEVANT_SOURCE"})


if __name__ == "__main__":
    unittest.main()
