from __future__ import annotations

import re

from .schemas import QueryAnalysis
from .text_utils import tokenize


DEADLINE_TERMS = {
    "deadline",
    "hạn",
    "han",
    "nộp",
    "nop",
    "lịch",
    "lich",
    "dời",
    "doi",
    "đổi",
    "quy định",
    "quy",
    "định",
    "cách nộp",
}
OFFICIAL_LINK_TERMS = {"link", "đường", "url", "form", "slide", "bài giảng", "tài liệu"}
OFFICIAL_ANNOUNCEMENT_TERMS = {
    "workshop",
    "ws",
    "office hours",
    "office hour",
    "mentor duty",
    "ngân hàng đề",
    "đề tài",
    "zoom",
    "điểm danh",
    "diễn ra",
    "lúc mấy giờ",
    "mấy giờ",
    "thời gian",
    "địa điểm",
    "đăng ký",
    "chọn đề tài",
}
SHARING_TERMS = {
    "thread",
    "chia",
    "sẻ",
    "kinh",
    "nghiệm",
    "tool",
    "công",
    "cụ",
    "repo",
    "repository",
    "github",
    "prompt",
    "guardrail",
    "agent",
    "automation",
    "augmentation",
}
OUT_OF_SCOPE_TERMS = {"private", "riêng tư", "dm", "inbox", "thông tin cá nhân", "số điện thoại"}
AMBIGUOUS_PATTERNS = [
    r"^cp\d+\s*(thế nào|sao|là gì)?\??$",
    r"^(có )?link (không|ko|k)\??$",
    r"^bài .+ hôm trước( đâu)?\??$",
    r"^cái .+ hôm trước( đâu)?\??$",
]


def classify_query(query: str, *, thread_id: str | None = None) -> QueryAnalysis:
    normalized = query.strip().lower()
    tokens = set(tokenize(normalized))

    if _contains_any(normalized, OUT_OF_SCOPE_TERMS):
        return QueryAnalysis(query=query, intent="out_of_scope")

    if thread_id or ("tóm tắt" in normalized and "thread" in normalized):
        return QueryAnalysis(
            query=query,
            intent="summarize_thread",
            source_kind="sharing_thread",
            thread_id=thread_id,
        )

    if _is_ambiguous(normalized, tokens):
        return QueryAnalysis(
            query=query,
            intent="ambiguous",
            clarify_question="Bạn muốn tìm thread Chia sẻ, link bài học, hay deadline/thông báo chính thức?",
        )

    if _contains_any(normalized, DEADLINE_TERMS | OFFICIAL_ANNOUNCEMENT_TERMS):
        return QueryAnalysis(
            query=query,
            intent="find_deadline",
            required_authority="official",
            source_kind="announcement",
        )

    if _contains_any(normalized, SHARING_TERMS):
        return QueryAnalysis(
            query=query,
            intent="find_sharing_thread",
            preferred_authority="community",
            source_kind="sharing_thread",
        )

    if _contains_any(normalized, OFFICIAL_LINK_TERMS):
        return QueryAnalysis(
            query=query,
            intent="find_official_link",
            required_authority="official",
            source_kind="announcement",
        )

    return QueryAnalysis(
        query=query,
        intent="find_sharing_thread",
        preferred_authority="community",
        source_kind="sharing_thread",
    )


def _contains_any(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)


def _is_ambiguous(text: str, tokens: set[str]) -> bool:
    if len(tokens) <= 2 and not _contains_any(
        text,
        DEADLINE_TERMS | OFFICIAL_ANNOUNCEMENT_TERMS | SHARING_TERMS | OFFICIAL_LINK_TERMS,
    ):
        return True
    return any(re.search(pattern, text) for pattern in AMBIGUOUS_PATTERNS)
