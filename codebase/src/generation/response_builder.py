from __future__ import annotations

from typing import Any

from ..core.schemas import EngineResponse, QueryAnalysis, ReasonCode, RetrievedChunk
from ..llm.interfaces import GroundedGenerator, LLMGenerationError


class ResponseBuilder:
    def __init__(self, grounded_generator: GroundedGenerator | None = None, fallback_to_template: bool = True) -> None:
        self.grounded_generator = grounded_generator
        self.fallback_to_template = fallback_to_template

    def compose_answer_payload(self, analysis: QueryAnalysis, retrieved: list[RetrievedChunk]) -> dict[str, Any]:
        if self.grounded_generator is not None:
            try:
                payload = self.grounded_generator.generate(analysis, retrieved)
                return _normalize_payload(payload)
            except LLMGenerationError:
                if not self.fallback_to_template:
                    raise

        return self._compose_template_payload(analysis, retrieved)

    def _compose_template_payload(self, analysis: QueryAnalysis, retrieved: list[RetrievedChunk]) -> dict[str, Any]:
        top = retrieved[0].chunk
        citations = [citation_from_retrieved(item) for item in retrieved[:3]]

        if analysis.intent in {"find_deadline", "find_official_link"}:
            answer = f"Mình tìm thấy nguồn chính thức phù hợp: {top.display_text} [source: {top.chunk_id}]"
            if top.external_urls:
                answer += f"\nLink gốc: {top.external_urls[0]}"
        elif analysis.intent == "find_sharing_thread":
            lines = ["Mình tìm thấy các thread Chia sẻ có thể hữu ích:"]
            for index, item in enumerate(retrieved[:3], start=1):
                chunk = item.chunk
                lines.append(f"{index}. {chunk.title} - {chunk.display_text[:220]} [source: {chunk.chunk_id}]")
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
        "score": item.score,
    }


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "answer": payload["answer"],
        "citations": payload["citations"],
    }
