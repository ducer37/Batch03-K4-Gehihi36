from __future__ import annotations

from dataclasses import dataclass

from .schemas import QueryAnalysis, ReasonCode, RetrievedChunk
from .text_utils import tokenize


SUPPORT_STOPWORDS = {
    "có",
    "không",
    "ko",
    "k",
    "là",
    "gì",
    "khi",
    "nào",
    "ngày",
    "lịch",
    "lich",
    "cuối",
    "khóa",
    "khoa",
    "cho",
    "mình",
    "xin",
    "cái",
    "bài",
    "thread",
    "chia",
    "sẻ",
    "link",
    "diễn",
    "ra",
    "lúc",
    "mấy",
    "giờ",
    "đâu",
    "theo",
    "thông",
    "báo",
    "hôm",
    "nay",
}


@dataclass(slots=True)
class SufficiencyResult:
    can_answer: bool
    reason_code: ReasonCode | None = None
    message: str | None = None
    clarify_question: str | None = None


class SufficiencyGate:
    def evaluate(self, analysis: QueryAnalysis, retrieved: list[RetrievedChunk]) -> SufficiencyResult:
        if not retrieved:
            if analysis.required_authority == "official":
                return SufficiencyResult(
                    can_answer=False,
                    reason_code="OFFICIAL_SOURCE_MISSING",
                    message="Mình chưa tìm thấy nguồn Thông báo/official đủ chắc để xác nhận.",
                )
            return SufficiencyResult(
                can_answer=False,
                reason_code="NO_RELEVANT_SOURCE",
                message="Mình chưa tìm thấy nguồn phù hợp trong corpus đã whitelist.",
            )

        if analysis.route == "thread_summary" and analysis.thread_id:
            return SufficiencyResult(can_answer=True)

        if not has_direct_overlap(analysis.query, retrieved):
            return SufficiencyResult(
                can_answer=False,
                reason_code="INSUFFICIENT_EVIDENCE",
                message="Mình tìm thấy một số nguồn gần chủ đề, nhưng chưa đủ căn cứ trực tiếp để trả lời chắc chắn.",
                clarify_question="Bạn có thể hỏi cụ thể hơn không? Ví dụ: têm theo từ khóa, tên chủ đề, hoặc loại nội dung bạn đang cần.",
            )

        return SufficiencyResult(can_answer=True)


def has_direct_overlap(query: str, retrieved: list[RetrievedChunk]) -> bool:
    query_terms = {term for term in tokenize(query) if len(term) >= 3 and term not in SUPPORT_STOPWORDS}
    if not query_terms:
        return False
    top_text = " ".join(f"{item.chunk.title} {item.chunk.display_text}" for item in retrieved[:3]).lower()
    overlap = [term for term in query_terms if term.lower() in top_text]
    required_overlap = 1 if len(query_terms) <= 2 else 2
    return len(overlap) >= required_overlap
