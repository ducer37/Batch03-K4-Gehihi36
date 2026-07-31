from __future__ import annotations

from typing import Any

from ..core.scope import ChannelConfig
from .normalizer import DiscordSourceConfig, message_to_snapshot_record, thread_to_snapshot_record


class DiscordDependencyError(RuntimeError):
    pass


def source_config_from_channel(channel: ChannelConfig) -> DiscordSourceConfig:
    return DiscordSourceConfig(
        channel_id=channel.channel_id,
        name=channel.name,
        source_kind=channel.source_kind,
        authority=channel.authority,
        course=channel.course,
        category=channel.category,
        forum_channel_id=channel.forum_channel_id,
        forum_channel_name=channel.forum_channel_name,
        class_name=channel.class_name,
        thread_id=channel.thread_id,
        allow_bot_messages=channel.allow_bot_messages,
    )


async def collect_channel_records(channel: Any, config: DiscordSourceConfig, *, limit: int = 500) -> list[dict[str, Any]]:
    """Collect snapshot records from a Discord channel or forum.

    The function uses duck typing so unit tests do not need discord.py. At
    runtime the caller passes discord.py TextChannel, ForumChannel, or Thread
    objects.
    """

    if config.source_kind == "sharing_thread" or _has_thread_listing(channel) or _looks_like_thread(channel):
        thread_records = await _collect_forum_or_thread_records(channel, config, limit=limit)
        if thread_records:
            return thread_records
        if not hasattr(channel, "history"):
            return []

    records = []
    async for message in channel.history(limit=limit, oldest_first=True):
        record = message_to_snapshot_record(message, config)
        if record:
            records.append(record)
    return records


async def _collect_forum_or_thread_records(channel: Any, config: DiscordSourceConfig, *, limit: int) -> list[dict[str, Any]]:
    if _looks_like_thread(channel):
        record = await _thread_record(channel, config, limit=limit)
        return [record] if record else []

    thread_records = []
    for thread in list(getattr(channel, "threads", []) or []):
        if not _matches_configured_thread(thread, config):
            continue
        record = await _thread_record(thread, config, limit=limit)
        if record:
            thread_records.append(record)

    archived_threads = getattr(channel, "archived_threads", None)
    if callable(archived_threads):
        try:
            async for thread in archived_threads(limit=limit):
                if not _matches_configured_thread(thread, config):
                    continue
                record = await _thread_record(thread, config, limit=limit)
                if record:
                    thread_records.append(record)
        except Exception:
            pass

    return _dedupe_by_source_id(thread_records)


async def _thread_record(thread: Any, config: DiscordSourceConfig, *, limit: int) -> dict[str, Any] | None:
    messages = []
    async for message in thread.history(limit=limit, oldest_first=True):
        messages.append(message)
    return thread_to_snapshot_record(thread, messages, config)


def _looks_like_thread(channel: Any) -> bool:
    return bool(getattr(channel, "parent_id", None)) and hasattr(channel, "history")


def _has_thread_listing(channel: Any) -> bool:
    return bool(getattr(channel, "threads", None)) or callable(getattr(channel, "archived_threads", None))


def _matches_configured_thread(thread: Any, config: DiscordSourceConfig) -> bool:
    if not config.thread_id:
        return True
    return str(getattr(thread, "id", "") or "") == config.thread_id


def _dedupe_by_source_id(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    deduped = []
    for record in records:
        source_id = record.get("source_id")
        if source_id in seen:
            continue
        seen.add(source_id)
        deduped.append(record)
    return deduped


def ensure_discord_imported():
    try:
        import discord  # type: ignore[import-not-found]
    except Exception as exc:
        raise DiscordDependencyError("Install discord.py to use Discord sync: pip install -r requirements.txt") from exc
    return discord
