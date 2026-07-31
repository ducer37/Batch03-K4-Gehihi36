from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable


MENTION_RE = re.compile(r"<@!?\d+>|<@&\d+>")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]")
EMOJI_ONLY_RE = re.compile(r"^[\W_]+$", re.UNICODE)
URL_RE = re.compile(r"https?://[^\s<>()\[\]]+")

TRIVIAL_TEXT = {"ok", "okay", "cam on", "thanks", "thank you", "+1"}
OFFICIAL_ROLE_NAMES = {
    "admin",
    "administrator",
    "mentor",
    "teacher",
    "instructor",
    "giang vien",
    "giảng viên",
    "lab coach",
    "ta",
    "btc",
}
SYSTEM_PREFIXES = ("!", "/", ".")
TAG_KEYWORDS = {
    "deadline": "deadline",
    "lich": "schedule",
    "lịch": "schedule",
    "slide": "slide",
    "recording": "recording",
    "link": "link",
    "form": "form",
    "nop": "submission",
    "nộp": "submission",
    "github": "github",
    "repo": "repository",
    "repository": "repository",
    "prompt": "prompt",
    "guardrail": "guardrail",
    "rag": "rag",
    "agent": "agent",
    "tool": "tool",
    "api": "api",
    "qdrant": "qdrant",
    "embedding": "embedding",
}


@dataclass(slots=True)
class DiscordSourceConfig:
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


def message_to_snapshot_record(
    message: Any,
    config: DiscordSourceConfig,
    *,
    synced_at: str | None = None,
) -> dict[str, Any] | None:
    content = message_full_text(message)
    if should_skip_message(message, content, allow_bot=config.allow_bot_messages):
        return None

    guild_id = str(getattr(getattr(message, "guild", None), "id", "") or "")
    channel = getattr(message, "channel", None)
    channel_id = str(getattr(channel, "id", config.channel_id) or config.channel_id)
    message_id = str(getattr(message, "id", ""))
    thread_id = config.thread_id or _thread_id_for_message(message)
    authority = "official" if is_author_official(getattr(message, "author", None)) else config.authority
    title = title_from_content(content)
    created_at = isoformat_datetime(getattr(message, "created_at", None))
    synced_at = synced_at or datetime.now(timezone.utc).isoformat()

    record = {
        "source_id": stable_source_id(config, message_id),
        "source_kind": config.source_kind,
        "authority": authority,
        "channel": config.name,
        "channel_id": channel_id,
        "guild_id": guild_id or None,
        "thread_id": thread_id,
        "message_id": message_id,
        "title": title,
        "content": content,
        "comments": [],
        "url": discord_deep_link(guild_id, thread_id or channel_id, message_id),
        "created_at": created_at,
        "tags": auto_tags(content),
        "course": config.course,
        "category": config.category,
        "forum_channel_id": config.forum_channel_id,
        "forum_channel_name": config.forum_channel_name,
        "class_name": config.class_name,
        "synced_at": synced_at,
    }
    record["external_urls"] = extract_urls(content)
    record["content_hash"] = content_hash(record)
    return _drop_none(record)


def thread_to_snapshot_record(
    thread: Any,
    messages: Iterable[Any],
    config: DiscordSourceConfig,
    *,
    synced_at: str | None = None,
) -> dict[str, Any] | None:
    usable_messages = [
        message
        for message in messages
        if not should_skip_message(message, message_full_text(message), allow_bot=config.allow_bot_messages)
    ]
    if not usable_messages:
        return None

    root = usable_messages[0]
    root_text = message_full_text(root)
    guild_id = str(getattr(getattr(root, "guild", None), "id", "") or getattr(getattr(thread, "guild", None), "id", "") or "")
    root_channel = getattr(root, "channel", None)
    fallback_thread_id = config.thread_id or getattr(root_channel, "id", "")
    thread_id = str(getattr(thread, "id", fallback_thread_id))
    parent_id = str(getattr(thread, "parent_id", "") or config.forum_channel_id or config.channel_id)
    synced_at = synced_at or datetime.now(timezone.utc).isoformat()

    comments = []
    external_urls = extract_urls(root_text)
    for index, message in enumerate(usable_messages[1:], start=1):
        text = message_full_text(message)
        external_urls.extend(extract_urls(text))
        comments.append(
            _drop_none(
                {
                    "comment_id": f"{thread_id}-reply-{index:03d}",
                    "message_id": str(getattr(message, "id", "")),
                    "author": author_name(getattr(message, "author", None)),
                    "content": text,
                    "created_at": isoformat_datetime(getattr(message, "created_at", None)),
                }
            )
        )

    record = {
        "source_id": f"thread_{thread_id}",
        "source_kind": "sharing_thread" if config.source_kind != "announcement" else config.source_kind,
        "authority": config.authority,
        "channel": config.name,
        "channel_id": parent_id,
        "guild_id": guild_id or None,
        "thread_id": thread_id,
        "message_id": str(getattr(root, "id", "")),
        "title": str(getattr(thread, "name", "") or title_from_content(root_text)),
        "content": root_text,
        "comments": comments,
        "url": discord_deep_link(guild_id, thread_id, str(getattr(root, "id", ""))),
        "created_at": isoformat_datetime(getattr(root, "created_at", None)),
        "tags": sorted(set(auto_tags(root_text) + auto_tags(str(getattr(thread, "name", ""))))),
        "course": config.course,
        "category": config.category,
        "forum_channel_id": config.forum_channel_id or parent_id,
        "forum_channel_name": config.forum_channel_name or config.name,
        "class_name": config.class_name or str(getattr(thread, "name", "") or ""),
        "synced_at": synced_at,
        "external_urls": sorted(set(external_urls)),
    }
    record["content_hash"] = content_hash(record)
    return _drop_none(record)


def message_full_text(message: Any) -> str:
    content = clean_text(str(getattr(message, "content", "") or ""))
    attachments = []
    for attachment in getattr(message, "attachments", []) or []:
        filename = str(getattr(attachment, "filename", "attachment") or "attachment")
        url = str(getattr(attachment, "url", "") or "")
        if url:
            attachments.append(f"File dinh kem: [{filename}]({url})")
    return clean_text("\n".join(part for part in [content, *attachments] if part))


def should_skip_message(message: Any, content: str, *, allow_bot: bool = False) -> bool:
    author = getattr(message, "author", None)
    if getattr(author, "bot", False) and not allow_bot:
        return True
    stripped = content.strip()
    if not stripped:
        return True
    if stripped.startswith(SYSTEM_PREFIXES):
        return True
    normalized = stripped.lower()
    if normalized in TRIVIAL_TEXT:
        return True
    if len(normalized) < 5:
        return True
    return bool(EMOJI_ONLY_RE.fullmatch(normalized))


def is_author_official(author: Any) -> bool:
    if author is None:
        return False
    permissions = getattr(author, "guild_permissions", None)
    if getattr(permissions, "administrator", False) or getattr(permissions, "manage_messages", False):
        return True
    for role in getattr(author, "roles", []) or []:
        role_name = str(getattr(role, "name", "") or "").lower()
        if role_name in OFFICIAL_ROLE_NAMES:
            return True
    name = author_name(author).lower()
    return any(token in name for token in ("mentor", "admin", "ta_", "giangvien", "labcoach"))


def author_name(author: Any) -> str:
    if author is None:
        return ""
    return str(getattr(author, "display_name", None) or getattr(author, "name", "") or "")


def clean_text(text: str) -> str:
    text = MENTION_RE.sub("", text)
    text = CONTROL_RE.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def title_from_content(content: str, max_length: int = 120) -> str:
    for line in content.splitlines():
        stripped = line.strip().strip("*_# ").strip()
        if stripped:
            return stripped if len(stripped) <= max_length else stripped[: max_length - 3] + "..."
    return "Discord message"


def auto_tags(text: str) -> list[str]:
    lower = text.lower()
    return sorted({tag for keyword, tag in TAG_KEYWORDS.items() if keyword in lower})[:6]


def extract_urls(text: str) -> list[str]:
    return sorted(set(URL_RE.findall(text or "")))


def content_hash(record: dict[str, Any]) -> str:
    payload = "|".join(
        str(record.get(key, ""))
        for key in ("source_kind", "authority", "channel_id", "thread_id", "message_id", "title", "content")
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def stable_source_id(config: DiscordSourceConfig, message_id: str) -> str:
    prefix = re.sub(r"[^a-zA-Z0-9]+", "_", config.name.lower()).strip("_") or "discord"
    return f"{prefix}_{message_id}"


def discord_deep_link(guild_id: str, channel_or_thread_id: str, message_id: str) -> str | None:
    if not (guild_id and channel_or_thread_id and message_id):
        return None
    return f"https://discord.com/channels/{guild_id}/{channel_or_thread_id}/{message_id}"


def isoformat_datetime(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    return str(value)


def _thread_id_for_message(message: Any) -> str | None:
    channel = getattr(message, "channel", None)
    if channel is None:
        return None
    if getattr(channel, "parent_id", None):
        return str(getattr(channel, "id", ""))
    return None


def _drop_none(data: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if value is not None and value != ""}
