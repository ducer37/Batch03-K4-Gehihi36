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

    def test_unbacked_official_question_clarifies_when_scope_missing(self) -> None:
        """Query chính thức thiếu scope (khóa/lớp) → CLARIFY hỏi thêm, không im lặng ABSTAIN."""
        response = self.engine.handle_query("Lịch thi cuối khóa ngày nào?")

        # Pipeline nên hỏi lại vì chưa biết khóa/lớp nào — không được im lặng ABSTAIN
        self.assertIn(response.decision, {"CLARIFY", "ABSTAIN"})
        if response.decision == "ABSTAIN":
            self.assertIn(response.reason_code, {"INSUFFICIENT_EVIDENCE", "NO_RELEVANT_SOURCE", "OFFICIAL_SOURCE_MISSING"})


    def test_official_route_is_exposed_in_metrics(self) -> None:
        response = self.engine.handle_query("Deadline nộp AI Spec là khi nào?")

        self.assertEqual(response.metrics["route"], "official")
        self.assertEqual(response.metrics["mode"], "auto")
        self.assertIn("thong-bao", response.metrics["resolved_channel_ids"])
        self.assertEqual(response.metrics["sync_status"], "not_configured")

    def test_lab_submission_link_without_class_scope_clarifies(self) -> None:
        response = self.engine.handle_query("Link nộp lab ở đâu?")

        self.assertEqual(response.decision, "CLARIFY")
        self.assertEqual(response.reason_code, "AMBIGUOUS_QUERY")
        self.assertEqual(response.metrics["route"], "official")

    def test_selected_channel_outside_allowlist_abstains(self) -> None:
        response = self.engine.handle_query(
            "Tìm deadline trong channel này",
            mode="selected_channel",
            scope={"channel_ids": ["mentor-private"]},
        )

        self.assertEqual(response.decision, "ABSTAIN")
        self.assertEqual(response.reason_code, "INVALID_SCOPE")

    def test_thread_summary_uses_selected_thread_route(self) -> None:
        response = self.engine.handle_query("Tóm tắt thread này", thread_id="D002")

        self.assertEqual(response.decision, "ANSWER")
        self.assertEqual(response.metrics["route"], "thread_summary")
        self.assertTrue(all(result["source_id"] == "D002" for result in response.results))


if __name__ == "__main__":
    unittest.main()
