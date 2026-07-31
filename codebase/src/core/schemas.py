from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


SourceKind = Literal["announcement", "sharing_thread"]
Authority = Literal["official", "community"]
ChunkKind = Literal["announcement", "thread_post", "thread_reply", "thread_summary"]
UserMode = Literal["auto", "official", "sharing", "selected_channel"]
Route = Literal[
    "official",
    "sharing_discovery",
    "thread_summary",
    "ambiguous",
    "out_of_scope",
]
Intent = Literal[
    "find_deadline",
    "find_official_link",
    "find_sharing_thread",
    "summarize_thread",
    "ambiguous",
    "out_of_scope",
]
Decision = Literal["ANSWER", "CLARIFY", "ABSTAIN"]
ReasonCode = Literal[
    "OFFICIAL_SOURCE_MISSING",
    "INSUFFICIENT_EVIDENCE",
    "AMBIGUOUS_QUERY",
    "INVALID_SCOPE",
    "OUT_OF_SCOPE",
    "SOURCE_CONFLICT",
    "CITATION_VERIFICATION_FAILED",
    "NO_RELEVANT_SOURCE",
]


@dataclass(slots=True)
class SourceDocument:
    source_id: str
    source_kind: SourceKind
    authority: Authority
    title: str
    guild_id: str | None = None
    channel_id: str | None = None
    thread_id: str | None = None
    created_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Chunk:
    chunk_id: str
    source_id: str
    chunk_kind: ChunkKind
    authority: Authority
    title: str
    embedding_text: str
    display_text: str
    external_urls: list[str] = field(default_factory=list)
    guild_id: str | None = None
    channel_id: str | None = None
    thread_id: str | None = None
    message_id: str | None = None
    parent_message_id: str | None = None
    discord_deep_link: str | None = None
    created_at: str | None = None
    chunk_index: int = 1
    chunk_count: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    def group_key(self) -> str:
        return self.thread_id or self.source_id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RetrievedChunk:
    chunk: Chunk
    score: float
    dense_rank: int | None = None
    lexical_rank: int | None = None
    fused_rank: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = self.chunk.to_dict()
        data.update(
            {
                "score": self.score,
                "dense_rank": self.dense_rank,
                "lexical_rank": self.lexical_rank,
                "fused_rank": self.fused_rank,
            }
        )
        return data


@dataclass(slots=True)
class QueryScope:
    guild_id: str | None = None
    course: str | None = None
    category: str | None = None
    forum_channel_id: str | None = None
    forum_channel_name: str | None = None
    class_name: str | None = None
    channel_ids: list[str] = field(default_factory=list)
    thread_id: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "QueryScope":
        if data is None:
            return cls()
        category = data.get("category") or data.get("class_type") or data.get("forum_channel")
        return cls(
            guild_id=data.get("guild_id"),
            course=data.get("course"),
            category=category,
            forum_channel_id=data.get("forum_channel_id"),
            forum_channel_name=data.get("forum_channel_name") or data.get("forum_channel"),
            class_name=data.get("class_name") or data.get("class"),
            channel_ids=list(data.get("channel_ids") or []),
            thread_id=data.get("thread_id"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_filters(self) -> dict[str, str]:
        filters = {
            "guild_id": self.guild_id,
            "course": self.course,
            "category": self.category,
            "forum_channel_id": self.forum_channel_id,
            "forum_channel_name": self.forum_channel_name,
            "class_name": self.class_name,
        }
        return {key: str(value) for key, value in filters.items() if value}


@dataclass(slots=True)
class QueryAnalysis:
    query: str
    intent: Intent
    route: Route
    mode: UserMode = "auto"
    required_authority: Authority | None = None
    preferred_authority: Authority | None = None
    source_kind: SourceKind | None = None
    thread_id: str | None = None
    scope: QueryScope = field(default_factory=QueryScope)
    resolved_channel_ids: list[str] = field(default_factory=list)
    resolved_scope_filters: dict[str, str] = field(default_factory=dict)
    sync_status: str = "not_configured"
    clarify_question: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class EngineResponse:
    decision: Decision
    answer: str
    reason_code: ReasonCode | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)
    results: list[dict[str, Any]] = field(default_factory=list)
    query_analysis: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    steps: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
