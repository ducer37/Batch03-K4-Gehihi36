from __future__ import annotations

from typing import Any

from ..core.schemas import Chunk, SourceDocument
from ..core.text_utils import extract_urls, normalize_text, pack_units, split_semantic_units, token_count


def chunk_documents(documents: list[SourceDocument]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for document in documents:
        raw = document.metadata.get("raw", {})
        if document.source_kind == "announcement":
            chunks.extend(_chunk_announcement(document, raw))
        else:
            chunks.extend(_chunk_thread(document, raw))
    return chunks


def _chunk_announcement(document: SourceDocument, raw: dict[str, Any]) -> list[Chunk]:
    content = normalize_text(raw.get("content"))
    parts = [content] if token_count(content) <= 320 else pack_units(split_semantic_units(content))
    return _make_chunks(
        document=document,
        parts=parts,
        chunk_kind="announcement",
        message_id=raw.get("message_id") or document.source_id,
        parent_message_id=None,
        context_prefix=document.title,
    )


def _chunk_thread(document: SourceDocument, raw: dict[str, Any]) -> list[Chunk]:
    chunks: list[Chunk] = []

    post_text = normalize_text(raw.get("content"))
    post_parts = [post_text] if token_count(post_text) <= 320 else pack_units(split_semantic_units(post_text))
    chunks.extend(
        _make_chunks(
            document=document,
            parts=post_parts,
            chunk_kind="thread_post",
            message_id=raw.get("message_id") or f"{document.source_id}-post",
            parent_message_id=None,
            context_prefix=document.title,
        )
    )

    comments = raw.get("comments") or []
    for comment_index, comment in enumerate(comments, start=1):
        if isinstance(comment, str):
            comment = {"content": comment}
        text = normalize_text(comment.get("content"))
        if not text:
            continue
        message_id = comment.get("message_id") or comment.get("comment_id") or f"{document.source_id}-reply-{comment_index}"
        embedding_prefix = document.title
        if token_count(text) < 18 and post_text:
            embedding_prefix = f"{document.title}\nNgữ cảnh post chính: {post_text[:500]}"
        chunks.extend(
            _make_chunks(
                document=document,
                parts=[text],
                chunk_kind="thread_reply",
                chunk_id_label=f"thread_reply-{comment_index:03d}",
                message_id=message_id,
                parent_message_id=raw.get("message_id") or f"{document.source_id}-post",
                context_prefix=embedding_prefix,
            )
        )

    summary = _thread_summary(document, raw)
    if summary:
        chunks.extend(
            _make_chunks(
                document=document,
                parts=[summary],
                chunk_kind="thread_summary",
                message_id=raw.get("message_id") or f"{document.source_id}-summary",
                parent_message_id=None,
                context_prefix=document.title,
            )
        )
    return _renumber_source_chunks(chunks)


def _thread_summary(document: SourceDocument, raw: dict[str, Any]) -> str:
    tags = raw.get("tags") or []
    tag_text = ", ".join(str(tag) for tag in tags)
    content = normalize_text(raw.get("content"))
    if not content:
        return ""
    summary = f"{document.title}\n"
    if tag_text:
        summary += f"Tags: {tag_text}\n"
    summary += content[:700]
    return normalize_text(summary)


def _make_chunks(
    document: SourceDocument,
    parts: list[str],
    chunk_kind: str,
    message_id: Any,
    parent_message_id: Any,
    context_prefix: str,
    chunk_id_label: str | None = None,
) -> list[Chunk]:
    clean_parts = [normalize_text(part) for part in parts if normalize_text(part)]
    total = len(clean_parts)
    chunks: list[Chunk] = []
    chunk_id_label = chunk_id_label or chunk_kind
    for index, part in enumerate(clean_parts, start=1):
        chunk_id = f"{document.source_id}-{chunk_id_label}-{index:03d}"
        embedding_text = f"passage: {context_prefix}\n{part}" if context_prefix else f"passage: {part}"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                source_id=document.source_id,
                chunk_kind=chunk_kind,  # type: ignore[arg-type]
                authority=document.authority,
                title=document.title,
                embedding_text=embedding_text,
                display_text=part,
                external_urls=extract_urls(f"{context_prefix}\n{part}"),
                guild_id=document.guild_id,
                channel_id=document.channel_id,
                thread_id=document.thread_id,
                message_id=str(message_id) if message_id is not None else None,
                parent_message_id=str(parent_message_id) if parent_message_id is not None else None,
                discord_deep_link=_deep_link(document, message_id),
                created_at=document.created_at,
                chunk_index=index,
                chunk_count=total,
                metadata=_chunk_metadata(document),
            )
        )
    return chunks


def _chunk_metadata(document: SourceDocument) -> dict[str, Any]:
    metadata = {"source_kind": document.source_kind}
    for key in (
        "channel",
        "course",
        "category",
        "forum_channel_id",
        "forum_channel_name",
        "class_name",
        "room",
        "synced_at",
        "content_hash",
    ):
        value = document.metadata.get(key)
        if value:
            metadata[key] = value
    return metadata


def _renumber_source_chunks(chunks: list[Chunk]) -> list[Chunk]:
    total = len(chunks)
    for index, chunk in enumerate(chunks, start=1):
        chunk.chunk_index = index
        chunk.chunk_count = total
    return chunks


def _deep_link(document: SourceDocument, message_id: Any) -> str | None:
    raw_url = document.metadata.get("url")
    if raw_url and not (document.guild_id and document.channel_id and message_id):
        return str(raw_url)
    if not (document.guild_id and document.channel_id and message_id):
        return str(raw_url) if raw_url else None
    channel_or_thread = document.thread_id or document.channel_id
    return f"https://discord.com/channels/{document.guild_id}/{channel_or_thread}/{message_id}"
