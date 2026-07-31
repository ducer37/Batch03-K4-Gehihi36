from __future__ import annotations

from pathlib import Path

from .core.citation_verifier import verify_citations
from .core.policy import classify_query
from .core.schemas import EngineResponse, QueryAnalysis, RetrievedChunk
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
    ) -> None:
        self.retriever = retriever
        self.trace_logger = TraceLogger(trace_path)
        self.sufficiency_gate = sufficiency_gate or SufficiencyGate()
        self.response_builder = response_builder or ResponseBuilder(grounded_generator=grounded_generator)

    @classmethod
    def from_snapshot(cls, snapshot_path: str | Path, trace_path: str | Path | None = None) -> "RagEngine":
        return cls(HybridRetriever.from_snapshot(snapshot_path), trace_path=trace_path)

    def handle_query(self, query: str, *, thread_id: str | None = None) -> EngineResponse:
        analysis = classify_query(query, thread_id=thread_id)

        if analysis.intent == "out_of_scope":
            response = self.response_builder.abstain_response(
                analysis,
                [],
                "INSUFFICIENT_EVIDENCE",
                "Mình chỉ tìm trong các nguồn Discord đã whitelist, không xử lý nội dung riêng tư hoặc ngoài phạm vi.",
            )
            self.trace_logger.write(query, analysis, [], response)
            return response

        if analysis.intent == "ambiguous":
            response = self.response_builder.clarify_response(analysis)
            self.trace_logger.write(query, analysis, [], response)
            return response

        retrieved = self._retrieve(analysis)
        sufficiency = self.sufficiency_gate.evaluate(analysis, retrieved)

        if not sufficiency.can_answer:
            response_retrieved = retrieved
            message = sufficiency.message or "Mình chưa đủ căn cứ để trả lời chắc chắn."
            reason_code = sufficiency.reason_code or "INSUFFICIENT_EVIDENCE"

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
            self.trace_logger.write(query, analysis, retrieved, response, verification=verification)
            return response

        response = self.response_builder.answer_response(analysis, retrieved, payload)
        self.trace_logger.write(query, analysis, retrieved, response, verification=verification)
        return response

    def _retrieve(self, analysis: QueryAnalysis) -> list[RetrievedChunk]:
        return self.retriever.retrieve(
            analysis.query,
            required_authority=analysis.required_authority,
            preferred_authority=analysis.preferred_authority,
            source_kind=analysis.source_kind,
            thread_id=analysis.thread_id,
        )

    def _retrieve_related_community(self, query: str) -> list[RetrievedChunk]:
        return self.retriever.retrieve(
            query,
            preferred_authority="community",
            source_kind=None,
            context_top_k=3,
        )
