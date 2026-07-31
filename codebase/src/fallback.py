"""
fallback.py — LLM Failure Fallback Handler
Discord Knowledge Finder — Nhóm Gehihi36

Khi nào trigger:
    - LLM timeout
    - API error (429, 500, 503)
    - LLM trả về response không parse được

Nguyên tắc thiết kế (spec §5, HAX G8):
    - KHÔNG generate câu trả lời tổng hợp
    - KHÔNG hallucinate nội dung
    - CHỈ hiện top sources từ retriever với snippet + URL
    - Ghi rõ lý do fallback
"""

from datetime import datetime
from typing import Optional


# ============================================================
# Error classification
# ============================================================

class LLMError(Exception):
    """Base exception cho các lỗi LLM."""
    pass

class LLMTimeoutError(LLMError):
    pass

class LLMRateLimitError(LLMError):
    pass

class LLMAPIError(LLMError):
    pass

class LLMParseError(LLMError):
    """LLM trả về nhưng response không parse được."""
    pass


# Map error type sang message thân thiện với user
ERROR_MESSAGES = {
    "LLMTimeoutError": "Hệ thống mất quá nhiều thời gian để phản hồi. Vui lòng thử lại.",
    "LLMRateLimitError": "Hệ thống đang quá tải (rate limit). Vui lòng thử lại sau vài giây.",
    "LLMAPIError": "Hệ thống gặp sự cố kết nối. Vui lòng thử lại.",
    "LLMParseError": "Hệ thống nhận được phản hồi không hợp lệ. Vui lòng thử lại.",
    "unknown": "Hệ thống gặp sự cố không xác định. Vui lòng thử lại.",
}


# ============================================================
# Fallback response builder
# ============================================================

def fallback_response(
    query: str,
    top_sources: list[dict],
    error: Optional[Exception] = None,
    error_type: Optional[str] = None,
    max_sources: int = 3,
) -> dict:
    """
    Tạo fallback response khi LLM lỗi.

    Args:
        query: Query gốc của user
        top_sources: Kết quả từ retriever (đã có score và rank)
        error: Exception object nếu có
        error_type: Override error type string nếu không có exception
        max_sources: Số source tối đa hiện trong fallback (default 3)

    Returns:
        dict với schema:
            decision: "fallback"
            answer: None  (QUAN TRỌNG: không generate)
            message: chuỗi thân thiện giải thích lý do
            top_sources: list[dict] — top sources để user tự xem
            error_type: str
            fallback_at: ISO timestamp
    """
    # Xác định error type
    if error is not None:
        err_type = type(error).__name__
    elif error_type is not None:
        err_type = error_type
    else:
        err_type = "unknown"

    user_message = ERROR_MESSAGES.get(err_type, ERROR_MESSAGES["unknown"])

    # Chỉ lấy tối đa max_sources
    safe_sources = top_sources[:max_sources] if top_sources else []

    # Format sources để hiện (tối giản, không generate thêm)
    formatted_sources = []
    for src in safe_sources:
        formatted_sources.append({
            "rank": src.get("rank", "?"),
            "citation_id": src.get("citation_id", ""),
            "source_type": src.get("source_type", "community"),
            "title": src.get("title", "(Không có tiêu đề)"),
            "content_snippet": src.get("content_snippet", "")[:200],
            "url": src.get("url", ""),
            "score": src.get("score", 0.0),
        })

    return {
        "decision": "fallback",
        "answer": None,  # BẮT BUỘC: không generate
        "message": (
            f"{user_message}\n\n"
            f"Dưới đây là các nguồn liên quan nhất mình tìm được "
            f"(bạn có thể mở trực tiếp để xem):"
            if formatted_sources else
            f"{user_message}\n\nKhông tìm thấy nguồn liên quan trong dữ liệu hiện tại."
        ),
        "top_sources": formatted_sources,
        "error_type": err_type,
        "fallback_at": datetime.now().isoformat(),
        "query": query,
    }


# ============================================================
# Context manager / decorator để wrap LLM calls
# ============================================================

def with_fallback(
    query: str,
    retrieved_sources: list[dict],
    llm_call_fn,
    *args,
    **kwargs,
) -> dict:
    """
    Wrapper: thử gọi LLM, nếu lỗi thì trả về fallback_response.

    Sử dụng:
        result = with_fallback(
            query=query,
            retrieved_sources=top_sources,
            llm_call_fn=my_llm_function,
            query=query,
            sources=top_sources,
        )

    Args:
        query: Query gốc
        retrieved_sources: Kết quả từ retriever
        llm_call_fn: Callable — hàm gọi LLM
        *args, **kwargs: Tham số truyền vào llm_call_fn

    Returns:
        Kết quả từ LLM nếu thành công, hoặc fallback_response nếu lỗi.
    """
    try:
        return llm_call_fn(*args, **kwargs)
    except LLMTimeoutError as e:
        return fallback_response(query, retrieved_sources, error=e)
    except LLMRateLimitError as e:
        return fallback_response(query, retrieved_sources, error=e)
    except LLMAPIError as e:
        return fallback_response(query, retrieved_sources, error=e)
    except LLMParseError as e:
        return fallback_response(query, retrieved_sources, error=e)
    except Exception as e:
        # Catch-all: log nhưng không leak exception ra ngoài
        return fallback_response(query, retrieved_sources, error_type="unknown")


# ============================================================
# Format fallback cho user (CLI / UI)
# ============================================================

def format_fallback_for_display(fallback: dict) -> str:
    """Render fallback response thành chuỗi hiển thị cho user."""
    lines = [
        "⚠️  " + fallback["message"],
        "",
    ]
    for src in fallback.get("top_sources", []):
        badge = "🔵" if src["source_type"] == "official" else "🟢"
        lines.append(
            f"  [{src['rank']}] {badge} {src['title']}\n"
            f"      {src['content_snippet'][:150]}...\n"
            f"      🔗 {src['url']}"
        )
    if not fallback.get("top_sources"):
        lines.append("  (Không có nguồn liên quan)")
    return "\n".join(lines)


# ============================================================
# CLI demo
# ============================================================

if __name__ == "__main__":
    import json, sys
    sys.path.insert(0, ".")

    from ingest import IngestPipeline
    from retriever import Retriever

    snapshot = "codebase/data/discord_snapshot_sample.json"
    query = "deadline nộp bài là khi nào?"

    pipeline = IngestPipeline(snapshot).run()
    retriever = Retriever(pipeline)
    top_sources = retriever.search(query)

    # Simulate LLM timeout
    print("\n=== Giả lập LLM timeout ===")
    result = fallback_response(
        query=query,
        top_sources=top_sources,
        error=LLMTimeoutError("Connection timed out after 30s"),
    )
    print(format_fallback_for_display(result))
    print("\n=== JSON ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))
