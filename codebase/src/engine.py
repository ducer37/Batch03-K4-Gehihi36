from __future__ import annotations

from pathlib import Path

from .core.citation_verifier import verify_citations
from .core.policy import classify_query
from .core.schemas import EngineResponse, QueryAnalysis, QueryScope, RetrievedChunk, UserMode
from .core.scope import ScopeRegistry
from .core.sufficiency import SufficiencyGate
from .core.trace_logger import TraceLogger
from .generation.response_builder import ResponseBuilder, result_card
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
    ) -> EngineResponse:
        analysis = classify_query(query, thread_id=thread_id, mode=mode, scope=scope)

        scope_resolution = self.scope_registry.resolve(analysis)
        if scope_resolution.clarify_question:
            analysis.clarify_question = scope_resolution.clarify_question
            response = self.response_builder.clarify_response(analysis)
            self._attach_metrics(response, analysis)
            self.trace_logger.write(query, analysis, [], response)
            return response

        if not scope_resolution.valid:
            response = self.response_builder.abstain_response(
                analysis,
                [],
                "INVALID_SCOPE",
                scope_resolution.reason or "Scope/channel không nằm trong allowlist.",
            )
            self._attach_metrics(response, analysis)
            self.trace_logger.write(query, analysis, [], response)
            return response

        analysis.resolved_channel_ids = scope_resolution.channel_ids
        analysis.resolved_scope_filters = scope_resolution.scope_filters or {}

        if analysis.intent == "out_of_scope":
            response = self.response_builder.abstain_response(
                analysis,
                [],
                "OUT_OF_SCOPE",
                "Mình chỉ hỗ trợ tìm thông tin trong các nguồn Discord đã sync/whitelist. Câu hỏi này nằm ngoài phạm vi hoặc có dấu hiệu yêu cầu bỏ qua guardrail, nên mình không trả lời.",
            )
            self._attach_metrics(response, analysis)
            self.trace_logger.write(query, analysis, [], response)
            return response

        if analysis.intent == "ambiguous":
            response = self.response_builder.clarify_response(analysis)
            self._attach_metrics(response, analysis)
            self.trace_logger.write(query, analysis, [], response)
            return response

        retrieved = self._retrieve(analysis)
        sufficiency = self.sufficiency_gate.evaluate(analysis, retrieved)

        if not sufficiency.can_answer:
            response_retrieved = retrieved
            message = sufficiency.message or "Mình chưa đủ căn cứ để trả lời chắc chắn."
            reason_code = sufficiency.reason_code or "INSUFFICIENT_EVIDENCE"

            # Nếu có câu hỏi làm rõ → CLARIFY thay vì ABSTAIN
            if reason_code == "INSUFFICIENT_EVIDENCE" and sufficiency.clarify_question:
                analysis.clarify_question = sufficiency.clarify_question
                response = self.response_builder.clarify_response(analysis)
                # Đính kèm result gần nhất để user tham khảo
                response.results = [result_card(item) for item in retrieved[:3]]
                self._attach_metrics(response, analysis)
                self.trace_logger.write(query, analysis, retrieved, response)
                return response

            if reason_code == "OFFICIAL_SOURCE_MISSING":
                community_related = self._retrieve_related_community(query)
                if community_related:
                    response_retrieved = community_related
                    message = (
                        "Mình chưa tìm thấy nguồn Thông báo/official đủ chắc để xác nhận. "
                        "Có một số nguồn cộng đồng liên quan, nhưng chúng chưa được dùng để chốt thông tin chính thức."
                    )
                else:
                    reason_code = "NO_RELEVANT_SOURCE"
                    message = "Mình chưa tìm thấy nguồn phù hợp trong corpus đã whitelist."

            response = self.response_builder.abstain_response(
                analysis,
                response_retrieved,
                reason_code,
                message,
            )
            self._attach_metrics(response, analysis)
            self.trace_logger.write(query, analysis, response_retrieved, response)
            return response

        payload = self.response_builder.compose_answer_payload(analysis, retrieved)
        verification = verify_citations(
            payload,
            retrieved,
            requires_official_date=analysis.required_authority == "official",
        )
        if not verification.valid:
            response = self.response_builder.abstain_response(
                analysis,
                retrieved,
                verification.reason_code or "CITATION_VERIFICATION_FAILED",
                "Mình tìm thấy một số nguồn liên quan nhưng chưa thể xác minh đủ chắc chắn để tạo câu trả lời. Bạn có thể kiểm tra các bài sau:",
            )
            self._attach_metrics(response, analysis)
            self.trace_logger.write(query, analysis, retrieved, response, verification=verification)
            return response

        response = self.response_builder.answer_response(analysis, retrieved, payload)
        self._attach_metrics(response, analysis)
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
