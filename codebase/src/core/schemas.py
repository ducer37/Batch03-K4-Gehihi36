from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


SourceKind = Literal["announcement", "sharing_thread"]
Authority = Literal["official", "community"]
ChunkKind = Literal["announcement", "thread_post", "thread_reply", "thread_summary"]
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
class QueryAnalysis:
    query: str
    intent: Intent
    required_authority: Authority | None = None
    preferred_authority: Authority | None = None
    source_kind: SourceKind | None = None
    thread_id: str | None = None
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

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
