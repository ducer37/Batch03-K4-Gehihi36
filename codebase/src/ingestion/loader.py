from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..core.schemas import Authority, SourceDocument, SourceKind
from ..core.text_utils import normalize_text


ANNOUNCEMENT_CHANNELS = {"thong-bao", "announcement", "announcements", "official"}
SHARING_CHANNELS = {"chia-se", "sharing", "sharing-forum", "forum"}


def load_snapshot(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        raise ValueError("Discord snapshot must be a JSON array.")
    return data


def normalize_documents(raw_items: list[dict[str, Any]]) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    seen: set[str] = set()

    for index, item in enumerate(raw_items, start=1):
        source_id = str(item.get("source_id") or item.get("id") or f"S{index:04d}")
        if source_id in seen:
            raise ValueError(f"Duplicate source_id: {source_id}")
        seen.add(source_id)

        channel = str(item.get("channel") or item.get("channel_name") or "").strip()
        source_kind = _infer_source_kind(item, channel)
        authority = _infer_authority(item, source_kind)
        thread_id = item.get("thread_id")
        if not thread_id and source_kind == "sharing_thread" and not item.get("channel_id") and not item.get("message_id"):
            thread_id = source_id

        documents.append(
            SourceDocument(
                source_id=source_id,
                source_kind=source_kind,
                authority=authority,
                title=normalize_text(item.get("title")) or _fallback_title(source_kind, source_id),
                guild_id=_string_or_none(item.get("guild_id")),
                channel_id=_string_or_none(item.get("channel_id") or channel),
                thread_id=_string_or_none(thread_id),
                created_at=_string_or_none(item.get("created_at")),
                metadata={
                    "raw": item,
                    "channel": channel,
                    "tags": item.get("tags") or [],
                    "url": item.get("url"),
                    "course": _string_or_none(item.get("course")),
                    "category": _string_or_none(item.get("category") or item.get("class_type")),
                    "forum_channel_id": _string_or_none(item.get("forum_channel_id")),
                    "forum_channel_name": _string_or_none(item.get("forum_channel_name") or item.get("forum_channel")),
                    "class_name": _string_or_none(item.get("class_name") or item.get("class")),
                    "room": _string_or_none(item.get("room")),
                    "synced_at": _string_or_none(item.get("synced_at")),
                    "content_hash": _string_or_none(item.get("content_hash")),
                },
            )
        )
    return documents


def load_documents(path: str | Path) -> list[SourceDocument]:
    return normalize_documents(load_snapshot(path))


def _infer_source_kind(item: dict[str, Any], channel: str) -> SourceKind:
    explicit = item.get("source_kind")
    if explicit in {"announcement", "sharing_thread"}:
        return explicit
    normalized_channel = channel.lower()
    if normalized_channel in ANNOUNCEMENT_CHANNELS:
        return "announcement"
    if normalized_channel in SHARING_CHANNELS or item.get("comments") is not None:
        return "sharing_thread"
    return "sharing_thread"


def _infer_authority(item: dict[str, Any], source_kind: SourceKind) -> Authority:
    explicit = item.get("authority") or item.get("source_type")
    if explicit in {"official", "community"}:
        return explicit
    return "official" if source_kind == "announcement" else "community"


def _fallback_title(source_kind: SourceKind, source_id: str) -> str:
    if source_kind == "announcement":
        return f"Thông báo {source_id}"
    return f"Thread chia sẻ {source_id}"


def _string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
