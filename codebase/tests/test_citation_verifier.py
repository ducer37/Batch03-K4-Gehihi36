from __future__ import annotations

import unittest

from src.core.citation_verifier import verify_citations
from src.core.schemas import Chunk, RetrievedChunk


class CitationVerifierTest(unittest.TestCase):
    def setUp(self) -> None:
        chunk = Chunk(
            chunk_id="D001-announcement-001",
            source_id="D001",
            chunk_kind="announcement",
            authority="official",
            title="Thông báo deadline",
            embedding_text="passage: Deadline CP2 là 15:00 ngày 31/07. Link: https://example.com/form",
            display_text="Deadline CP2 là 15:00 ngày 31/07. Link: https://example.com/form",
            external_urls=["https://example.com/form"],
            discord_deep_link="https://discord.com/channels/guild/channel/message",
        )
        self.retrieved = [RetrievedChunk(chunk=chunk, score=1.0)]

    def test_valid_citation_passes(self) -> None:
        payload = {
            "answer": "Deadline CP2 là 15:00 ngày 31/07. Link: https://example.com/form",
            "citations": [
                {
                    "source_id": "D001",
                    "chunk_id": "D001-announcement-001",
                    "external_urls": ["https://example.com/form"],
                    "discord_deep_link": "https://discord.com/channels/guild/channel/message",
                }
            ],
        }

        result = verify_citations(payload, self.retrieved, requires_official_date=True)

        self.assertTrue(result.valid)
        self.assertEqual(result.verified_urls, ["https://example.com/form"])

    def test_fabricated_url_fails(self) -> None:
        payload = {
            "answer": "Link: https://evil.example.com",
            "citations": [{"source_id": "D001", "chunk_id": "D001-announcement-001"}],
        }

        result = verify_citations(payload, self.retrieved)

        self.assertFalse(result.valid)
        self.assertEqual(result.reason_code, "CITATION_VERIFICATION_FAILED")

    def test_wrong_chunk_id_fails(self) -> None:
        payload = {
            "answer": "Deadline CP2 là 15:00 ngày 31/07.",
            "citations": [{"source_id": "D001", "chunk_id": "missing"}],
        }

        result = verify_citations(payload, self.retrieved)

        self.assertFalse(result.valid)


if __name__ == "__main__":
    unittest.main()
