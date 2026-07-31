from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.ingestion.chunking import chunk_documents
from src.ingestion.loader import load_documents
from src.retrieval.embeddings import HashingEmbeddingModel
from src.retrieval.hybrid import HybridRetriever


SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "discord_snapshot_sample.json"


class RagCoreTest(unittest.TestCase):
    def test_ingest_and_chunk_schema(self) -> None:
        documents = load_documents(SNAPSHOT)
        chunks = chunk_documents(documents)

        self.assertEqual(len(documents), 3)
        self.assertTrue(any(chunk.chunk_kind == "announcement" for chunk in chunks))
        self.assertTrue(any(chunk.chunk_kind == "thread_post" for chunk in chunks))
        self.assertTrue(any(chunk.chunk_kind == "thread_reply" for chunk in chunks))
        self.assertTrue(any(chunk.chunk_kind == "thread_summary" for chunk in chunks))
        self.assertTrue(all(chunk.chunk_id and chunk.source_id for chunk in chunks))

    def test_required_authority_filters_deadline_to_official(self) -> None:
        retriever = HybridRetriever.from_snapshot(SNAPSHOT, embedding_model=HashingEmbeddingModel())
        results = retriever.retrieve(
            "Deadline nộp AI Spec là khi nào?",
            required_authority="official",
        )

        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0].chunk.source_id, "D001")
        self.assertEqual(results[0].chunk.authority, "official")

    def test_sharing_thread_retrieval(self) -> None:
        retriever = HybridRetriever.from_snapshot(SNAPSHOT, embedding_model=HashingEmbeddingModel())
        results = retriever.retrieve(
            "Có thread nào chia sẻ về prompt guardrail không?",
            preferred_authority="community",
            source_kind="sharing_thread",
        )

        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0].chunk.source_id, "D002")
        self.assertEqual(results[0].chunk.authority, "community")


    def test_scope_filters_for_forum_post_class(self) -> None:
        snapshot = [
            {
                "source_id": "K3-AI01-LAB",
                "channel": "Thuc hanh",
                "channel_id": "forum-practice",
                "source_kind": "announcement",
                "authority": "official",
                "title": "Lop AI01 - lab",
                "content": "Link nop lab AI01 la https://example.com/ai01",
                "course": "K3",
                "category": "thuc_hanh",
                "forum_channel_name": "Thuc hanh",
                "class_name": "AI01",
                "url": "https://discord.com/channels/guild/forum-practice/thread-ai01",
            },
            {
                "source_id": "K3-AI02-LAB",
                "channel": "Thuc hanh",
                "channel_id": "forum-practice",
                "source_kind": "announcement",
                "authority": "official",
                "title": "Lop AI02 - lab",
                "content": "Link nop lab AI02 la https://example.com/ai02",
                "course": "K3",
                "category": "thuc_hanh",
                "forum_channel_name": "Thuc hanh",
                "class_name": "AI02",
                "url": "https://discord.com/channels/guild/forum-practice/thread-ai02",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            snapshot_path = Path(directory) / "snapshot.json"
            snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
            retriever = HybridRetriever.from_snapshot(snapshot_path, embedding_model=HashingEmbeddingModel())

        results = retriever.retrieve(
            "link nop lab",
            required_authority="official",
            source_kind="announcement",
            scope_filters={"course": "K3", "category": "thuc_hanh", "class_name": "AI01"},
        )

        self.assertGreaterEqual(len(results), 1)
        self.assertTrue(all(item.chunk.metadata.get("class_name") == "AI01" for item in results))


if __name__ == "__main__":
    unittest.main()
