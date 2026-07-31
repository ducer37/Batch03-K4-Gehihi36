from __future__ import annotations

from typing import Any

from ..core.schemas import EngineResponse, QueryAnalysis, ReasonCode, RetrievedChunk
from ..core.text_utils import tokenize
from ..llm.interfaces import GroundedGenerator, LLMGenerationError


class ResponseBuilder:
    def __init__(self, grounded_generator: GroundedGenerator | None = None, fallback_to_template: bool = True) -> None:
        self.grounded_generator = grounded_generator
        self.fallback_to_template = fallback_to_template

    def compose_answer_payload(self, analysis: QueryAnalysis, retrieved: list[RetrievedChunk]) -> dict[str, Any]:
        answer_chunks = _select_answer_chunks(analysis, retrieved)
        if self.grounded_generator is not None:
            try:
                payload = self.grounded_generator.generate(analysis, answer_chunks)
                return _normalize_payload(payload)
            except LLMGenerationError:
                if not self.fallback_to_template:
                    raise

        return self._compose_template_payload(analysis, answer_chunks)

    def _compose_template_payload(self, analysis: QueryAnalysis, retrieved: list[RetrievedChunk]) -> dict[str, Any]:
        top = retrieved[0].chunk
        citations = [citation_from_retrieved(item) for item in retrieved[:3]]

        if analysis.intent in {"find_deadline", "find_official_link"}:
            answer = f"Mình tìm thấy nguồn chính thức phù hợp: {top.display_text} [source: {top.chunk_id}]"
            if top.external_urls:
                answer += f"\nLink gốc: {top.external_urls[0]}"
        elif analysis.intent == "find_sharing_thread":
            heading = (
                "Mình tìm thấy các thread/thông báo trong diễn đàn phù hợp:"
                if top.authority == "official"
                else "Mình tìm thấy các thread Chia sẻ có thể hữu ích:"
            )
            lines = [heading]
            for index, item in enumerate(retrieved[:3], start=1):
                chunk = item.chunk
                lines.append(f"{index}. {chunk.title} - {_excerpt(chunk.display_text)} [source: {chunk.chunk_id}]")
            answer = "\n".join(lines)
        elif analysis.intent == "summarize_thread":
            answer = f"Tóm tắt nhanh từ thread được chọn: {top.display_text} [source: {top.chunk_id}]"
        else:
            answer = f"Mình tìm thấy nguồn liên quan: {top.display_text} [source: {top.chunk_id}]"

        return {"answer": answer, "citations": citations}

    def answer_response(
        self,
        analysis: QueryAnalysis,
        retrieved: list[RetrievedChunk],
        payload: dict[str, Any],
    ) -> EngineResponse:
        return EngineResponse(
            decision="ANSWER",
            answer=payload["answer"],
            citations=payload["citations"],
            results=[result_card(item) for item in retrieved],
            query_analysis=analysis.to_dict(),
        )

    def clarify_response(self, analysis: QueryAnalysis) -> EngineResponse:
        return EngineResponse(
            decision="CLARIFY",
            reason_code="AMBIGUOUS_QUERY",
            answer=analysis.clarify_question or "Bạn có thể nói rõ hơn bạn muốn tìm loại nguồn nào không?",
            query_analysis=analysis.to_dict(),
        )

    def abstain_response(
        self,
        analysis: QueryAnalysis,
        retrieved: list[RetrievedChunk],
        reason_code: ReasonCode,
        answer: str,
    ) -> EngineResponse:
        return EngineResponse(
            decision="ABSTAIN",
            reason_code=reason_code,
            answer=answer,
            results=[result_card(item) for item in retrieved[:3]],
            query_analysis=analysis.to_dict(),
        )


def citation_from_retrieved(item: RetrievedChunk) -> dict[str, Any]:
    chunk = item.chunk
    return {
        "source_id": chunk.source_id,
        "chunk_id": chunk.chunk_id,
        "chunk_kind": chunk.chunk_kind,
        "authority": chunk.authority,
        "title": chunk.title,
        "discord_deep_link": chunk.discord_deep_link,
        "external_urls": chunk.external_urls,
    }


def result_card(item: RetrievedChunk) -> dict[str, Any]:
    chunk = item.chunk
    return {
        "source_id": chunk.source_id,
        "chunk_id": chunk.chunk_id,
        "title": chunk.title,
        "authority": chunk.authority,
        "chunk_kind": chunk.chunk_kind,
        "excerpt": chunk.display_text[:300],
        "discord_deep_link": chunk.discord_deep_link,
        "external_urls": chunk.external_urls,
        "scope": {
            "course": chunk.metadata.get("course"),
            "category": chunk.metadata.get("category"),
            "forum_channel_name": chunk.metadata.get("forum_channel_name"),
            "class_name": chunk.metadata.get("class_name"),
            "room": chunk.metadata.get("room"),
        },
        "score": item.score,
    }


def _select_answer_chunks(analysis: QueryAnalysis, retrieved: list[RetrievedChunk]) -> list[RetrievedChunk]:
    if analysis.intent != "find_sharing_thread":
        return retrieved

    grouped = _dedupe_thread_results(retrieved)
    query_terms = _meaningful_terms(analysis.query)
    if not query_terms:
        return grouped

    matched = [item for item in grouped if _meaningful_terms(f"{item.chunk.title} {item.chunk.display_text}") & query_terms]
    return matched or grouped[:1]


def _dedupe_thread_results(retrieved: list[RetrievedChunk]) -> list[RetrievedChunk]:
    by_group: dict[str, RetrievedChunk] = {}
    for item in retrieved:
        key = item.chunk.group_key()
        current = by_group.get(key)
        if current is None or _chunk_priority(item) < _chunk_priority(current):
            by_group[key] = item
    return sorted(by_group.values(), key=lambda item: item.fused_rank or 999999)


def _chunk_priority(item: RetrievedChunk) -> tuple[int, int]:
    priority = {
        "thread_summary": 0,
        "thread_post": 1,
        "thread_reply": 2,
        "announcement": 0,
    }
    return (priority.get(item.chunk.chunk_kind, 9), item.fused_rank or 999999)


def _excerpt(text: str, limit: int = 220) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[: limit - 3].rstrip()}..."


def _meaningful_terms(text: str) -> set[str]:
    stopwords = {
        "bai",
        "bài",
        "co",
        "có",
        "cua",
        "của",
        "duoc",
        "được",
        "khong",
        "không",
        "nao",
        "nào",
        "noi",
        "nói",
        "thread",
        "ve",
        "về",
        "chia",
        "se",
        "sẻ",
    }
    return {token for token in tokenize(text) if len(token) >= 3 and token not in stopwords}


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "answer": payload["answer"],
        "citations": payload["citations"],
    }
