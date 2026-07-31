from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from .schemas import QueryAnalysis


@dataclass(slots=True)
class ChannelConfig:
    channel_id: str
    name: str
    source_kind: str
    authority: str
    course: str = "all"
    category: str = "general"
    forum_channel_id: str | None = None
    forum_channel_name: str | None = None
    class_name: str | None = None
    thread_id: str | None = None
    allow_bot_messages: bool = False
    allow_search: bool = True
    allow_sync: bool = True


@dataclass(slots=True)
class ScopeResolution:
    valid: bool
    channel_ids: list[str]
    scope_filters: dict[str, str] | None = None
    clarify_question: str | None = None
    reason: str | None = None


class ScopeRegistry:
    def __init__(self, channels: list[ChannelConfig]) -> None:
        self.channels = channels
        self.allowed_channel_ids = {channel.channel_id for channel in channels}

    @classmethod
    def default(cls) -> "ScopeRegistry":
        return cls(
            [
                ChannelConfig(
                    channel_id="thong-bao",
                    name="thong-bao",
                    source_kind="announcement",
                    authority="official",
                ),
                ChannelConfig(
                    channel_id="chia-se",
                    name="chia-se",
                    source_kind="sharing_thread",
                    authority="community",
                ),
            ]
        )

    @classmethod
    def from_file(cls, path: str | Path | None) -> "ScopeRegistry":
        if path is None:
            return cls.default()
        registry_path = Path(path)
        if not registry_path.exists():
            return cls.default()
        with registry_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        raw_channels = data.get("channels", data if isinstance(data, list) else [])
        channels = [ChannelConfig(**_channel_payload(item)) for item in raw_channels]
        return cls(channels or cls.default().channels)

    def resolve(self, analysis: QueryAnalysis) -> ScopeResolution:
        scope = analysis.scope

        if scope.channel_ids:
            invalid = [channel_id for channel_id in scope.channel_ids if channel_id not in self.allowed_channel_ids]
            if invalid:
                return ScopeResolution(
                    valid=False,
                    channel_ids=[],
                    reason=f"Channel không nằm trong allowlist: {', '.join(invalid)}",
                )
            return ScopeResolution(
                valid=True,
                channel_ids=list(scope.channel_ids),
                scope_filters=scope.to_filters(),
            )

        if analysis.mode == "selected_channel":
            return ScopeResolution(
                valid=False,
                channel_ids=[],
                clarify_question="Bạn muốn tìm trong channel nào? Mình chỉ có thể dùng channel đã được allowlist.",
                reason="selected_channel_missing",
            )

        if analysis.clarify_question and analysis.route == "official":
            return ScopeResolution(
                valid=False,
                channel_ids=[],
                clarify_question=analysis.clarify_question,
                reason="official_scope_missing",
            )

        matches = self._find_matches(
            source_kind=analysis.source_kind,
            authority=analysis.required_authority or analysis.preferred_authority,
            course=scope.course,
            category=scope.category,
            forum_channel_id=scope.forum_channel_id,
            forum_channel_name=scope.forum_channel_name,
            class_name=scope.class_name,
        )
        scope_filters = scope.to_filters()
        if matches:
            channel_ids = [channel.channel_id for channel in matches]
            return ScopeResolution(valid=True, channel_ids=channel_ids, scope_filters=scope_filters)
        return ScopeResolution(valid=True, channel_ids=[], scope_filters=scope_filters)

    def _find_matches(
        self,
        *,
        source_kind: str | None,
        authority: str | None,
        course: str | None,
        category: str | None,
        forum_channel_id: str | None,
        forum_channel_name: str | None,
        class_name: str | None,
    ) -> list[ChannelConfig]:
        matches: list[ChannelConfig] = []
        for channel in self.channels:
            if source_kind and channel.source_kind != source_kind:
                continue
            if authority and channel.authority != authority:
                continue
            if course and channel.course not in {course, "all"}:
                continue
            if category and channel.category not in {category, "general"}:
                continue
            if forum_channel_id and channel.forum_channel_id != forum_channel_id:
                continue
            if forum_channel_name and channel.forum_channel_name != forum_channel_name:
                continue
            if class_name and channel.class_name != class_name:
                continue
            if not channel.allow_search:
                continue
            matches.append(channel)
        return matches


def _channel_payload(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "channel_id": str(item["channel_id"]),
        "name": str(item.get("name") or item["channel_id"]),
        "source_kind": str(item["source_kind"]),
        "authority": str(item["authority"]),
        "course": str(item.get("course") or "all"),
        "category": str(item.get("category") or item.get("class_type") or "general"),
        "forum_channel_id": _optional_str(item.get("forum_channel_id")),
        "forum_channel_name": _optional_str(item.get("forum_channel_name") or item.get("forum_channel")),
        "class_name": _optional_str(item.get("class_name") or item.get("class")),
        "thread_id": _optional_str(item.get("thread_id")),
        "allow_bot_messages": bool(item.get("allow_bot_messages", False)),
        "allow_search": bool(item.get("allow_search", True)),
        "allow_sync": bool(item.get("allow_sync", True)),
    }


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


ChannelRegistry = ScopeRegistry
