from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .core.citation_verifier import verify_citations
from .core.policy import classify_query
from .core.schemas import EngineResponse, QueryAnalysis, QueryScope, RetrievedChunk, UserMode
from .core.scope import ScopeRegistry
from .core.step_trace import PipelineStep, StepTrace
from .core.sufficiency import SufficiencyGate
from .core.trace_logger import TraceLogger
from .generation.response_builder import ResponseBuilder
from .llm.interfaces import GroundedGenerator
from .retrieval.hybrid import HybridRetriever


class RagEngine:
    """Policy orchestrator over the deterministic RAG core."""

    def __init__(
        self,
        retriever: HybridRetriever,
        trace_path: str | Path | None = None,
        sufficiency_gate: SufficiencyGate | None = None,
        response_builder: ResponseBuilder | None = None,
        grounded_generator: GroundedGenerator | None = None,
        scope_registry: ScopeRegistry | None = None,
    ) -> None:
        self.retriever = retriever
        self.trace_logger = TraceLogger(trace_path)
        self.sufficiency_gate = sufficiency_gate or SufficiencyGate()
        self.response_builder = response_builder or ResponseBuilder(grounded_generator=grounded_generator)
        self.scope_registry = scope_registry or ScopeRegistry.default()

    @classmethod
    def from_snapshot(cls, snapshot_path: str | Path, trace_path: str | Path | None = None) -> "RagEngine":
        return cls(HybridRetriever.from_snapshot(snapshot_path), trace_path=trace_path)

    def handle_query(
        self,
        query: str,
        *,
        thread_id: str | None = None,
        mode: UserMode = "auto",
        scope: QueryScope | dict | None = None,
        on_step: Callable[[PipelineStep], None] | None = None,
    ) -> EngineResponse:
        """Answer a query and record every decision the pipeline makes.

        ``on_step`` is called as soon as each step finishes, so a caller can stream
        the reasoning timeline while the query is still running.
        """
        trace = StepTrace(on_step=on_step)

        with trace.step("receive", "Nhận câu hỏi") as step:
            step.set(
                f'"{_shorten(query)}"',
                mode=mode,
                thread_id=thread_id,
                scope_hint=_scope_hint(scope),
            )

        with trace.step("classify", "Phân tích ý định") as step:
            analysis = classify_query(query, thread_id=thread_id, mode=mode, scope=scope)
            step.set(
                f"Intent `{analysis.intent}` → route `{analysis.route}`",
                required_authority=analysis.required_authority or "không bắt buộc",
                preferred_authority=analysis.preferred_authority or "không ưu tiên",
                source_kind=analysis.source_kind or "mọi loại",
            )

        with trace.step("scope", "Kiểm tra scope/allowlist") as step:
            scope_resolution = self.scope_registry.resolve(analysis)
            if scope_resolution.clarify_question:
                step.stop("Scope chưa đủ rõ, cần hỏi lại người dùng.", question=scope_resolution.clarify_question)
            elif not scope_resolution.valid:
                step.stop(scope_resolution.reason or "Scope/channel không nằm trong allowlist.")
            else:
                step.set(
                    "Scope hợp lệ, tìm trong phạm vi đã whitelist.",
                    channel_ids=scope_resolution.channel_ids or "tất cả channel cho phép",
                    filters=scope_resolution.scope_filters or "không lọc thêm",
                )

        if scope_resolution.clarify_question:
            analysis.clarify_question = scope_resolution.clarify_question
            response = self.response_builder.clarify_response(analysis)
            return self._finalize(response, analysis, trace, query, [])

        if not scope_resolution.valid:
            response = self.response_builder.abstain_response(
                analysis,
                [],
                "INVALID_SCOPE",
                scope_resolution.reason or "Scope/channel không nằm trong allowlist.",
            )
            return self._finalize(response, analysis, trace, query, [])

        analysis.resolved_channel_ids = scope_resolution.channel_ids
        analysis.resolved_scope_filters = scope_resolution.scope_filters or {}

        if analysis.intent == "out_of_scope":
            trace.record("intent_gate", "Cổng chính sách", "Câu hỏi nằm ngoài phạm vi corpus.", status="stop")
            response = self.response_builder.abstain_response(
                analysis,
                [],
                "OUT_OF_SCOPE",
                "Mình chỉ tìm trong các nguồn Discord đã whitelist, không xử lý nội dung riêng tư hoặc ngoài phạm vi.",
            )
            return self._finalize(response, analysis, trace, query, [])

        if analysis.intent == "ambiguous":
            trace.record("intent_gate", "Cổng chính sách", "Câu hỏi mơ hồ, cần làm rõ trước khi tìm nguồn.", status="stop")
            response = self.response_builder.clarify_response(analysis)
            return self._finalize(response, analysis, trace, query, [])

        with trace.step("retrieve", "Truy hồi hybrid (dense + lexical)") as step:
            retrieved = self._retrieve(analysis)
            step.set(
                f"Lấy {len(retrieved)} chunk ứng viên." if retrieved else "Không có chunk nào khớp bộ lọc.",
                status="ok" if retrieved else "warn",
                top_score=round(retrieved[0].score, 4) if retrieved else None,
                authority_mix=_authority_mix(retrieved) or None,
                top_sources=[item.chunk.chunk_id for item in retrieved[:3]] or None,
            )

        with trace.step("sufficiency", "Cổng đủ căn cứ") as step:
            sufficiency = self.sufficiency_gate.evaluate(analysis, retrieved)
            if sufficiency.can_answer:
                step.set("Đủ căn cứ trực tiếp để soạn câu trả lời.")
            else:
                step.stop(
                    sufficiency.message or "Chưa đủ căn cứ để trả lời chắc chắn.",
                    reason_code=sufficiency.reason_code or "INSUFFICIENT_EVIDENCE",
                )

        if not sufficiency.can_answer:
            response_retrieved = retrieved
            message = sufficiency.message or "Mình chưa đủ căn cứ để trả lời chắc chắn."
            reason_code = sufficiency.reason_code or "INSUFFICIENT_EVIDENCE"

            if reason_code == "OFFICIAL_SOURCE_MISSING":
                with trace.step("community_fallback", "Tìm nguồn cộng đồng thay thế") as step:
                    community_related = self._retrieve_related_community(query)
                    if community_related:
                        response_retrieved = community_related
                        message = (
                            "Mình chưa tìm thấy nguồn Thông báo/official đủ chắc để xác nhận. "
                            "Có một số nguồn cộng đồng liên quan, nhưng chúng chưa được dùng để chốt thông tin chính thức."
                        )
                        step.warn(
                            f"Có {len(community_related)} nguồn cộng đồng liên quan, chỉ dùng để tham khảo.",
                            top_sources=[item.chunk.chunk_id for item in community_related[:3]],
                        )
                    else:
                        reason_code = "NO_RELEVANT_SOURCE"
                        message = "Mình chưa tìm thấy nguồn phù hợp trong corpus đã whitelist."
                        step.stop("Không có nguồn cộng đồng nào liên quan.")

            response = self.response_builder.abstain_response(
                analysis,
                response_retrieved,
                reason_code,
                message,
            )
            return self._finalize(response, analysis, trace, query, response_retrieved)

        with trace.step("compose", "Soạn câu trả lời có trích dẫn") as step:
            payload = self.response_builder.compose_answer_payload(analysis, retrieved)
            step.set(
                f"Dựng câu trả lời từ {len(payload.get('citations') or [])} trích dẫn.",
                generator="LLM grounded" if self.response_builder.grounded_generator else "deterministic template",
            )

        with trace.step("verify", "Xác minh trích dẫn") as step:
            verification = verify_citations(
                payload,
                retrieved,
                requires_official_date=analysis.required_authority == "official",
            )
            if verification.valid:
                step.set(
                    "Mọi trích dẫn đều khớp nguồn đã truy hồi.",
                    verified_urls=len(verification.verified_urls),
                    verified_dates=len(verification.verified_dates),
                )
            else:
                step.stop(
                    "Trích dẫn không xác minh được, chuyển sang ABSTAIN.",
                    reason_code=verification.reason_code or "CITATION_VERIFICATION_FAILED",
                )

        if not verification.valid:
            response = self.response_builder.abstain_response(
                analysis,
                retrieved,
                verification.reason_code or "CITATION_VERIFICATION_FAILED",
                "Mình tìm thấy một số nguồn liên quan nhưng chưa thể xác minh đủ chắc chắn để tạo câu trả lời. Bạn có thể kiểm tra các bài sau:",
            )
            return self._finalize(response, analysis, trace, query, retrieved, verification=verification)

        response = self.response_builder.answer_response(analysis, retrieved, payload)
        return self._finalize(response, analysis, trace, query, retrieved, verification=verification)

    def _finalize(
        self,
        response: EngineResponse,
        analysis: QueryAnalysis,
        trace: StepTrace,
        query: str,
        retrieved: list[RetrievedChunk],
        *,
        verification: Any | None = None,
    ) -> EngineResponse:
        trace.record(
            "decision",
            "Quyết định cuối",
            f"{response.decision} · {response.reason_code or 'OK'}",
            status="ok" if response.decision == "ANSWER" else "warn",
            citations=len(response.citations),
            sources_shown=len(response.results),
        )
        self._attach_metrics(response, analysis)
        response.steps = trace.to_list()
        self.trace_logger.write(query, analysis, retrieved, response, verification=verification)
        return response

    def _retrieve(self, analysis: QueryAnalysis) -> list[RetrievedChunk]:
        return self.retriever.retrieve(
            analysis.query,
            required_authority=analysis.required_authority,
            preferred_authority=analysis.preferred_authority,
            source_kind=analysis.source_kind,
            thread_id=analysis.thread_id,
            channel_ids=analysis.resolved_channel_ids or None,
            scope_filters=analysis.resolved_scope_filters or None,
        )

    def _retrieve_related_community(self, query: str) -> list[RetrievedChunk]:
        return self.retriever.retrieve(
            query,
            preferred_authority="community",
            source_kind=None,
            context_top_k=3,
        )

    @staticmethod
    def _attach_metrics(response: EngineResponse, analysis: QueryAnalysis) -> None:
        response.metrics.update(
            {
                "route": analysis.route,
                "mode": analysis.mode,
                "resolved_channel_ids": analysis.resolved_channel_ids,
                "resolved_scope_filters": analysis.resolved_scope_filters,
                "sync_status": analysis.sync_status,
            }
        )


def _shorten(text: str, limit: int = 90) -> str:
    normalized = " ".join(text.split())
    return normalized if len(normalized) <= limit else f"{normalized[: limit - 3]}..."


def _scope_hint(scope: QueryScope | dict | None) -> str | None:
    if scope is None:
        return None
    data = scope.to_dict() if isinstance(scope, QueryScope) else scope
    parts = [f"{key}={value}" for key, value in data.items() if value]
    return ", ".join(parts) if parts else None


def _authority_mix(retrieved: list[RetrievedChunk]) -> str:
    if not retrieved:
        return ""
    official = sum(1 for item in retrieved if item.chunk.authority == "official")
    return f"{official} official / {len(retrieved) - official} community"
