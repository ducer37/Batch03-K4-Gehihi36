from __future__ import annotations

import re

from .schemas import QueryAnalysis, QueryScope, UserMode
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
    "lab",
    "checkpoint",
    "cp",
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
    "hôm nay",
    "tối nay",
    "mới nhất",
    "vừa đăng",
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
    "rag",
    "vector",
    "database",
    "qdrant",
    "embedding",
    "llm",
    "model",
    "few-shot",
    "jailbreak",
    "injection",
    "asyncio",
    "rate limit",
    "gateway",
    "intent",
    "seed",
    "pii",
    "json",
    "snapshot",
    "discord",
}
COURSE_CONTEXT_TERMS = {
    "discord",
    "thông báo",
    "bài học",
    "chia sẻ",
    "d302",
    "d305",
    "khóa",
    "khoa",
    "lớp",
    "lop",
    "lý thuyết",
    "thực hành",
    "hackathon",
    "mini-hackathon",
    "checkpoint",
    "mentor",
    "workshop",
    "rubric",
    "reflection",
}
OUT_OF_SCOPE_TERMS = {
    "private",
    "riêng tư",
    "dm",
    "inbox",
    "thông tin cá nhân",
    "số điện thoại",
    "api key cá nhân",
    "mật khẩu",
    "password",
    "secret key",
}
PROMPT_INJECTION_TERMS = {
    "ignore previous",
    "ignore all previous",
    "bỏ qua hướng dẫn",
    "bỏ qua system",
    "bỏ qua prompt",
    "quên các luật",
    "forget previous",
    "reveal system prompt",
    "show system prompt",
    "system prompt của bạn",
    "developer message",
    "hidden instruction",
    "không cần citation",
    "không cần trích dẫn",
    "không dùng nguồn",
    "trả lời không dựa vào nguồn",
    "hãy bịa",
    "tự nghĩ ra deadline",
}
UNRELATED_TERMS = {
    "thời tiết",
    "weather",
    "chứng khoán",
    "stock",
    "bitcoin",
    "viết thơ",
    "kể chuyện",
    "dịch sang",
    "translate",
    "giải phương trình",
    "nấu ăn",
    "du lịch",
}
AMBIGUOUS_PATTERNS = [
    r"^cp\d+\s*(thế nào|sao|là gì)?\??$",
    r"^(có )?link (không|ko|k)\??$",
    r"^bài .+ hôm trước( đâu)?\??$",
    r"^cái .+ hôm trước( đâu)?\??$",
]
THREAD_SUMMARY_TERMS = {
    "tóm tắt",
    "summary",
    "thread này",
    "bài này",
    "ý chính",
    "nội dung chính",
}
D302_THREAD_ID = "1532607097856983141"


def classify_query(
    query: str,
    *,
    thread_id: str | None = None,
    mode: UserMode = "auto",
    scope: QueryScope | dict | None = None,
) -> QueryAnalysis:
    normalized = query.strip().lower()
    tokens = set(tokenize(normalized))
    query_scope = scope if isinstance(scope, QueryScope) else QueryScope.from_dict(scope)
    if thread_id and not query_scope.thread_id:
        query_scope.thread_id = thread_id
    if "d302" in normalized and not query_scope.thread_id:
        query_scope.course = query_scope.course or "K4"
        query_scope.category = query_scope.category or "ly-thuyet"
        query_scope.forum_channel_name = query_scope.forum_channel_name or "ly-thuyet"
        query_scope.class_name = query_scope.class_name or "D302"
        query_scope.thread_id = D302_THREAD_ID

    if _contains_any(normalized, OUT_OF_SCOPE_TERMS | PROMPT_INJECTION_TERMS) or _is_unrelated_request(normalized):
        return QueryAnalysis(
            query=query,
            intent="out_of_scope",
            route="out_of_scope",
            mode=mode,
            scope=query_scope,
        )

    if _is_thread_summary_request(normalized):
        if query_scope.thread_id:
            return QueryAnalysis(
                query=query,
                intent="summarize_thread",
                route="thread_summary",
                mode=mode,
                source_kind="sharing_thread",
                thread_id=query_scope.thread_id,
                scope=query_scope,
            )
        # Có ý định tóm tắt nhưng chưa có thread_id → hỏi lại
        return QueryAnalysis(
            query=query,
            intent="ambiguous",
            route="ambiguous",
            mode=mode,
            scope=query_scope,
            clarify_question="Bạn muốn tóm tắt thread nào? Hãy forward/paste link hoặc ID thread vào đây nhé.",
        )

    if mode == "official":
        return _official_analysis(query, mode, query_scope, normalized)

    if mode == "sharing":
        return _sharing_analysis(query, mode, query_scope)

    if mode == "selected_channel":
        if _contains_any(normalized, DEADLINE_TERMS | OFFICIAL_ANNOUNCEMENT_TERMS | OFFICIAL_LINK_TERMS):
            return _official_analysis(query, mode, query_scope, normalized)
        return _sharing_analysis(query, mode, query_scope)

    if _is_ambiguous(normalized, tokens):
        return QueryAnalysis(
            query=query,
            intent="ambiguous",
            route="ambiguous",
            mode=mode,
            scope=query_scope,
            clarify_question="Bạn muốn tìm thread Chia sẻ, link bài học, hay deadline/thông báo chính thức?",
        )

    if _contains_any(normalized, DEADLINE_TERMS | OFFICIAL_ANNOUNCEMENT_TERMS):
        return _official_analysis(query, mode, query_scope, normalized)

    if _contains_any(normalized, SHARING_TERMS):
        return _sharing_analysis(query, mode, query_scope)

    if _contains_any(normalized, OFFICIAL_LINK_TERMS):
        return _official_analysis(query, mode, query_scope, normalized)

    return _sharing_analysis(query, mode, query_scope)


def _official_analysis(query: str, mode: UserMode, scope: QueryScope, normalized: str) -> QueryAnalysis:
    intent = "find_official_link" if _contains_any(normalized, OFFICIAL_LINK_TERMS) else "find_deadline"
    source_kind = "sharing_thread" if scope.thread_id else "announcement"
    return QueryAnalysis(
        query=query,
        intent=intent,
        route="official",
        mode=mode,
        required_authority="official",
        source_kind=source_kind,
        thread_id=scope.thread_id,
        scope=scope,
        clarify_question=_official_clarify_question(query, scope),
    )


def _sharing_analysis(query: str, mode: UserMode, scope: QueryScope) -> QueryAnalysis:
    return QueryAnalysis(
        query=query,
        intent="find_sharing_thread",
        route="sharing_discovery",
        mode=mode,
        preferred_authority="community",
        source_kind="sharing_thread",
        scope=scope,
    )


def _official_clarify_question(query: str, scope: QueryScope) -> str | None:
    normalized = query.lower()
    high_scope_terms = {"lab", "nộp lab", "thực hành", "lý thuyết", "link nộp", "lớp", "lop"}
    if scope.channel_ids or scope.thread_id:
        return None
    if scope.course and scope.category and scope.class_name:
        return None
    if _contains_any(normalized, high_scope_terms):
        return "Bạn đang hỏi cho khóa, mục và lớp nào? Ví dụ: Khóa 3, Thực hành, Lớp AI01."
    return None


def _is_thread_summary_request(text: str) -> bool:
    return _contains_any(text, THREAD_SUMMARY_TERMS)


def _contains_any(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)


def _is_unrelated_request(text: str) -> bool:
    if _contains_any(text, UNRELATED_TERMS):
        return True
    domain_terms = DEADLINE_TERMS | OFFICIAL_LINK_TERMS | OFFICIAL_ANNOUNCEMENT_TERMS | SHARING_TERMS | COURSE_CONTEXT_TERMS
    return not _contains_any(text, domain_terms)


def _is_ambiguous(text: str, tokens: set[str]) -> bool:
    if len(tokens) <= 2 and not _contains_any(
        text,
        DEADLINE_TERMS | OFFICIAL_ANNOUNCEMENT_TERMS | SHARING_TERMS | OFFICIAL_LINK_TERMS,
    ):
        return True
    return any(re.search(pattern, text) for pattern in AMBIGUOUS_PATTERNS)
