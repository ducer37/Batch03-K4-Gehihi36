"""
trace_logger.py — Request Trace Logger
Discord Knowledge Finder — Nhóm Gehihi36

Mỗi request tạo ra 1 file JSON trace trong codebase/traces/.
Schema đầy đủ theo spec §4 (ARCHITECTURE.md).

Fields được log:
    - trace_id, timestamp
    - query, intent
    - retrieved_sources (list với citation_id + score + rank)
    - decision (answer / clarify / abstain / fallback)
    - final_answer
    - latency_ms
    - llm_called (bool)
    - fallback_triggered (bool)
    - error (string nếu có)
"""

import json
import time
import uuid
import os
from datetime import datetime
from pathlib import Path
from typing import Optional


# ============================================================
# Hằng số
# ============================================================

DEFAULT_TRACES_DIR = "codebase/traces"

VALID_DECISIONS = {"answer", "clarify", "abstain", "fallback"}
VALID_INTENTS = {"find_resource", "summarize_thread", "unclear", "out_of_scope"}


# ============================================================
# TraceLogger class
# ============================================================

class TraceLogger:
    """
    Logger ghi trace cho mỗi request.

    Sử dụng:
        logger = TraceLogger()

        # Bắt đầu trace
        trace = logger.start("deadline nộp bài là khi nào?")

        # ... xử lý pipeline ...

        # Lưu trace
        logger.finish(
            trace=trace,
            intent="find_resource",
            retrieved=[...],          # list[dict] từ retriever
            decision="answer",
            final_answer="...",
            llm_called=True,
            error=None,
        )
    """

    def __init__(self, traces_dir: str = DEFAULT_TRACES_DIR):
        self.traces_dir = Path(traces_dir)
        self.traces_dir.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------
    def start(self, query: str) -> dict:
        """
        Khởi tạo trace object. Gọi đầu tiên trong pipeline.
        Trả về trace dict — cần truyền vào finish() sau khi xử lý xong.
        """
        trace_id = f"trace_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        return {
            "trace_id": trace_id,
            "timestamp": datetime.now().astimezone().isoformat(),
            "query": query,
            "_start_time": time.perf_counter(),  # private, bị pop khi finish
        }

    # ----------------------------------------------------------
    def finish(
        self,
        trace: dict,
        intent: Optional[str],
        retrieved: list[dict],
        decision: str,
        final_answer: Optional[str],
        llm_called: bool,
        error: Optional[Exception] = None,
    ) -> str:
        """
        Hoàn thiện và lưu trace ra file JSON.

        Args:
            trace: dict từ start()
            intent: phân loại intent (find_resource / unclear / out_of_scope / ...)
            retrieved: list[dict] từ retriever.search() — chứa citation_id, score, rank
            decision: "answer" | "clarify" | "abstain" | "fallback"
            final_answer: nội dung câu trả lời (None nếu fallback/abstain)
            llm_called: có gọi LLM thật không
            error: Exception nếu có

        Returns:
            Đường dẫn file trace đã lưu.
        """
        # Tính latency
        start_time = trace.pop("_start_time", None)
        latency_ms = int((time.perf_counter() - start_time) * 1000) if start_time else -1

        # Validate
        if decision not in VALID_DECISIONS:
            decision = "unknown"
        if intent and intent not in VALID_INTENTS:
            intent = "unknown"

        # Build trace object
        trace_obj = {
            "trace_id": trace["trace_id"],
            "timestamp": trace["timestamp"],
            "query": trace["query"],
            "intent": intent,
            "retrieved_sources": [
                {
                    "citation_id": r.get("citation_id", ""),
                    "source_type": r.get("source_type", ""),
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "score": r.get("score", 0.0),
                    "rank": r.get("rank", 0),
                }
                for r in retrieved
            ],
            "decision": decision,
            "final_answer": final_answer,
            "latency_ms": latency_ms,
            "llm_called": llm_called,
            "fallback_triggered": (decision == "fallback"),
            "error": str(error) if error else None,
        }

        # Lưu file
        file_path = self.traces_dir / f"{trace['trace_id']}.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(trace_obj, f, ensure_ascii=False, indent=2)

        print(f"[TRACE] Saved: {file_path}")
        return str(file_path)

    # ----------------------------------------------------------
    def list_traces(self) -> list[str]:
        """Liệt kê tất cả trace files đã lưu."""
        return sorted(str(p) for p in self.traces_dir.glob("trace_*.json"))

    def load_trace(self, trace_id_or_path: str) -> dict:
        """Load một trace file theo trace_id hoặc path."""
        path = Path(trace_id_or_path)
        if not path.exists():
            # Thử tìm theo trace_id
            path = self.traces_dir / f"{trace_id_or_path}.json"
        with open(path, encoding="utf-8") as f:
            return json.load(f)


# ============================================================
# Convenience: tạo trace sample trực tiếp (không cần chạy pipeline)
# ============================================================

def create_sample_trace(
    trace_id: str,
    query: str,
    intent: str,
    retrieved_sources: list[dict],
    decision: str,
    final_answer: Optional[str],
    latency_ms: int,
    llm_called: bool,
    fallback_triggered: bool,
    error: Optional[str] = None,
    timestamp: Optional[str] = None,
) -> dict:
    """
    Tạo dict trace theo schema chuẩn (không cần TraceLogger instance).
    Dùng để tạo trace samples tĩnh cho repo.
    """
    return {
        "trace_id": trace_id,
        "timestamp": timestamp or datetime.now().astimezone().isoformat(),
        "query": query,
        "intent": intent,
        "retrieved_sources": retrieved_sources,
        "decision": decision,
        "final_answer": final_answer,
        "latency_ms": latency_ms,
        "llm_called": llm_called,
        "fallback_triggered": fallback_triggered,
        "error": error,
    }


# ============================================================
# CLI: tạo trace samples
# ============================================================

if __name__ == "__main__":
    import sys
    sys.path.insert(0, ".")
    from ingest import IngestPipeline
    from retriever import Retriever
    from fallback import LLMTimeoutError

    snapshot = "codebase/data/discord_snapshot_sample.json"

    # Ingest
    print("[TRACE_LOGGER] Ingesting pipeline...")
    pipeline = IngestPipeline(snapshot).run()
    retriever = Retriever(pipeline)
    logger = TraceLogger("codebase/traces")

    # === SAMPLE 1: Happy Path ===
    print("\n--- Tạo trace: happy_path ---")
    trace1 = logger.start("deadline nộp AI Spec là khi nào?")
    top = retriever.search("deadline nộp AI Spec là khi nào?")
    # Giả lập LLM đã answer
    logger.finish(
        trace=trace1,
        intent="find_resource",
        retrieved=top,
        decision="answer",
        final_answer=(
            "Deadline nộp AI Spec là 23:59 tối ngày 1. "
            "Spec cần đủ §1 User & Job, §2 Impact, §4 Thiết kế, §5-§6 Risk, "
            "§7 Golden Set ≥20 case và quality bar. [D001]"
        ),
        llm_called=True,
    )

    # === SAMPLE 2: Abstain Path ===
    print("\n--- Tạo trace: abstain ---")
    trace2 = logger.start("điểm thi cuối kỳ của mình bao nhiêu?")
    top2 = retriever.search("điểm thi cuối kỳ của mình bao nhiêu?")
    logger.finish(
        trace=trace2,
        intent="out_of_scope",
        retrieved=top2,
        decision="abstain",
        final_answer=None,
        llm_called=True,
    )

    # === SAMPLE 3: Fallback Path ===
    print("\n--- Tạo trace: fallback ---")
    trace3 = logger.start("link slide buổi agent đâu?")
    top3 = retriever.search("link slide buổi agent đâu?")
    # Giả lập LLM timeout → fallback
    logger.finish(
        trace=trace3,
        intent="find_resource",
        retrieved=top3,
        decision="fallback",
        final_answer=None,
        llm_called=False,
        error=LLMTimeoutError("timeout after 30s"),
    )

    print("\n=== Tất cả trace đã lưu ===")
    for t in logger.list_traces():
        print(f"  {t}")
