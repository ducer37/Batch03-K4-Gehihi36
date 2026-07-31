from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from src.sync.discord_connector import collect_channel_records
from src.sync.normalizer import DiscordSourceConfig, message_to_snapshot_record, thread_to_snapshot_record
from src.sync.snapshot_store import SnapshotStore


class AsyncHistory:
    def __init__(self, items: list[object]) -> None:
        self.items = items

    def __aiter__(self):
        self._index = 0
        return self

    async def __anext__(self):
        if self._index >= len(self.items):
            raise StopAsyncIteration
        item = self.items[self._index]
        self._index += 1
        return item


class DiscordSyncNormalizerTest(unittest.TestCase):
    def test_message_to_snapshot_record_keeps_scope_and_links(self) -> None:
        author = SimpleNamespace(
            name="mentor_duc",
            display_name="Mentor Duc",
            bot=False,
            roles=[SimpleNamespace(name="mentor")],
            guild_permissions=SimpleNamespace(administrator=False, manage_messages=False),
        )
        channel = SimpleNamespace(id=456)
        guild = SimpleNamespace(id=123)
        attachment = SimpleNamespace(filename="slides.pdf", url="https://example.com/slides.pdf")
        message = SimpleNamespace(
            id=789,
            guild=guild,
            channel=channel,
            author=author,
            content="Deadline nop lab AI01 la 23:59. Link nop: https://example.com/form",
            attachments=[attachment],
            created_at=datetime(2026, 7, 31, 9, 0, tzinfo=timezone.utc),
        )
        config = DiscordSourceConfig(
            channel_id="456",
            name="thong-bao-chung",
            source_kind="announcement",
            authority="official",
            course="K4",
            category="general",
        )

        record = message_to_snapshot_record(message, config, synced_at="2026-07-31T10:00:00+00:00")

        self.assertIsNotNone(record)
        assert record is not None
        self.assertEqual(record["source_id"], "thong_bao_chung_789")
        self.assertEqual(record["source_kind"], "announcement")
        self.assertEqual(record["authority"], "official")
        self.assertEqual(record["guild_id"], "123")
        self.assertEqual(record["channel_id"], "456")
        self.assertEqual(record["message_id"], "789")
        self.assertEqual(record["course"], "K4")
        self.assertEqual(record["url"], "https://discord.com/channels/123/456/789")
        self.assertIn("https://example.com/form", record["external_urls"])
        self.assertIn("https://example.com/slides.pdf", record["external_urls"])
        self.assertTrue(record["content_hash"])

    def test_thread_to_snapshot_record_groups_replies_as_comments(self) -> None:
        guild = SimpleNamespace(id=123)
        thread_channel = SimpleNamespace(id=999, parent_id=456)
        author = SimpleNamespace(
            name="student",
            display_name="Student",
            bot=False,
            roles=[],
            guild_permissions=SimpleNamespace(administrator=False, manage_messages=False),
        )
        root = SimpleNamespace(
            id=1001,
            guild=guild,
            channel=thread_channel,
            author=author,
            content="Mot bai chia se ve prompt guardrail trong RAG.",
            attachments=[],
            created_at=datetime(2026, 7, 31, 9, 0, tzinfo=timezone.utc),
        )
        reply = SimpleNamespace(
            id=1002,
            guild=guild,
            channel=thread_channel,
            author=author,
            content="Nen tach prompt classify va prompt answer de eval de hon.",
            attachments=[],
            created_at=datetime(2026, 7, 31, 9, 5, tzinfo=timezone.utc),
        )
        thread = SimpleNamespace(id=999, parent_id=456, name="Prompt guardrail", guild=guild)
        config = DiscordSourceConfig(
            channel_id="456",
            name="ly-thuyet",
            source_kind="sharing_thread",
            authority="community",
            course="K3",
            category="ly_thuyet",
            forum_channel_id="456",
            forum_channel_name="Ly thuyet",
        )

        record = thread_to_snapshot_record(thread, [root, reply], config)

        self.assertIsNotNone(record)
        assert record is not None
        self.assertEqual(record["source_id"], "thread_999")
        self.assertEqual(record["source_kind"], "sharing_thread")
        self.assertEqual(record["thread_id"], "999")
        self.assertEqual(record["channel_id"], "456")
        self.assertEqual(record["class_name"], "Prompt guardrail")
        self.assertEqual(len(record["comments"]), 1)
        self.assertEqual(record["comments"][0]["message_id"], "1002")


class DiscordConnectorTest(unittest.IsolatedAsyncioTestCase):
    async def test_collect_official_forum_thread_records(self) -> None:
        guild = SimpleNamespace(id=123)
        forum_channel = SimpleNamespace(id=456)
        author = SimpleNamespace(
            name="mentor",
            display_name="Mentor",
            bot=False,
            roles=[SimpleNamespace(name="mentor")],
            guild_permissions=SimpleNamespace(administrator=False, manage_messages=False),
        )
        thread_channel = SimpleNamespace(id=999, parent_id=456)
        root = SimpleNamespace(
            id=1001,
            guild=guild,
            channel=thread_channel,
            author=author,
            content="Link nop lab AI01: https://example.com/ai01",
            attachments=[],
            created_at=datetime(2026, 7, 31, 9, 0, tzinfo=timezone.utc),
        )
        thread = SimpleNamespace(
            id=999,
            parent_id=456,
            name="Lop AI01",
            guild=guild,
            history=lambda **_kwargs: AsyncHistory([root]),
        )
        forum_channel.threads = [thread]
        forum_channel.archived_threads = None
        config = DiscordSourceConfig(
            channel_id="456",
            name="thuc-hanh",
            source_kind="announcement",
            authority="official",
            course="K3",
            category="thuc_hanh",
            forum_channel_id="456",
            forum_channel_name="Thuc hanh",
        )

        records = await collect_channel_records(forum_channel, config)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["source_kind"], "announcement")
        self.assertEqual(records[0]["authority"], "official")
        self.assertEqual(records[0]["thread_id"], "999")
        self.assertEqual(records[0]["class_name"], "Lop AI01")


class SnapshotStoreTest(unittest.TestCase):
    def test_upsert_updates_existing_records(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            path.write_text(json.dumps([{"source_id": "A", "content": "old"}]), encoding="utf-8")
            store = SnapshotStore(path)

            records, inserted, updated = store.upsert(
                [
                    {"source_id": "A", "content": "new"},
                    {"source_id": "B", "content": "second"},
                ]
            )

            self.assertEqual(inserted, 1)
            self.assertEqual(updated, 1)
            self.assertEqual(len(records), 2)
            loaded = {record["source_id"]: record["content"] for record in store.load()}
            self.assertEqual(loaded["A"], "new")
            self.assertEqual(loaded["B"], "second")


if __name__ == "__main__":
    unittest.main()
