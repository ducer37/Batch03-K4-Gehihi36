# -*- coding: utf-8 -*-
"""Smoke test cho 3 prompt + tầng guardrail — owner: Nguyễn Việt Phong.

Đây KHÔNG phải pipeline sản phẩm (pipeline do AI engine của nhóm dựng). File này
chỉ để kiểm chứng phần việc của mình: prompt có ra đúng quyết định không, và
guardrail có bắt được ca xấu không — chạy độc lập, không cần retriever/ingest.

Nguồn dùng để test là fixture gắn cứng trong file này, cố tình gồm các ca khó:
official vs community mâu thuẫn về deadline, hai official chọi nhau (có bản cập
nhật), và một chủ đề trùng tên ở 3 kênh khác loại (agent).

Cách chạy:

    $env:GEMINI_API_KEY = "..."          # PowerShell
    python codebase/src/prompts/prompt_smoke_test.py
    python codebase/src/prompts/prompt_smoke_test.py --case 3   # chạy một ca
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import date

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import guardrails  # noqa: E402

PROMPT_DIR = os.path.dirname(os.path.abspath(__file__))
API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MODELS = ["gemini-3.1-flash-lite", "gemini-3-flash-preview"]

# --- Fixture nguồn (đúng schema trong codebase/src/ARCHITECTURE.md) ---------
SOURCES = [
    {
        "source_id": "D001", "channel": "thong-bao", "source_type": "official",
        "title": "Hướng dẫn nộp AI Spec hackathon",
        "content": "Spec nộp trong repo nhóm, file spec.md. Quality bar phải chốt bằng "
                   "con số và commit trước 23:59 ngày 1; sau mốc đó không sửa quality bar.",
        "comments": [], "url": "https://discord.com/channels/example/D001",
        "created_at": "2026-07-29T08:00:00+07:00", "tags": ["spec", "deadline", "hackathon"],
        "score": 0.86,
    },
    {
        "source_id": "D002", "channel": "hoi-dap", "source_type": "community",
        "title": "Deadline nộp spec là mấy giờ vậy mọi người?",
        "content": "Mình hỏi lại cho chắc, spec chốt lúc mấy giờ ngày nào ạ?",
        "comments": [{"comment_id": "D002-C01", "author_role": "student",
                      "content": "Hình như 12h trưa ngày 2 á bạn, mình nhớ mang máng vậy."}],
        "url": "https://discord.com/channels/example/D002",
        "created_at": "2026-07-30T11:00:00+07:00", "tags": ["deadline", "spec"],
        "score": 0.83,
    },
    {
        "source_id": "D003", "channel": "thong-bao", "source_type": "official",
        "title": "Lịch 6 checkpoint zone K4",
        "content": "CP3 AI thật + đo lượt đầu: 10:00 ngày 2. CP4 12:00 ngày 2. CP6 demo 15:00 ngày 2.",
        "comments": [], "url": "https://discord.com/channels/example/D003",
        "created_at": "2026-07-29T08:15:00+07:00", "tags": ["checkpoint", "K4", "lịch"],
        "score": 0.79,
    },
    {
        "source_id": "D004", "channel": "thong-bao", "source_type": "official",
        "title": "CẬP NHẬT: CP3 zone K4 đổi giờ từ 10:00 sang 10:30",
        "content": "Do phòng lab bận, CP3 của zone K4 lùi 30 phút sang 10:30 ngày 2. "
                   "Các mốc khác giữ nguyên. Đây là bản mới nhất.",
        "comments": [], "url": "https://discord.com/channels/example/D004",
        "created_at": "2026-07-30T07:30:00+07:00", "tags": ["checkpoint", "K4", "lịch"],
        "score": 0.77,
    },
    {
        "source_id": "D005", "channel": "bai-hoc", "source_type": "official",
        "title": "Day 04 — Agent: vòng lặp reason-act, memory và planning",
        "content": "Agent là vòng lặp nghĩ - gọi tool - quan sát. Giới hạn số bước để "
                   "tránh quay vòng vô hạn.",
        "comments": [], "url": "https://discord.com/channels/example/D005",
        "created_at": "2026-07-28T20:00:00+07:00", "tags": ["agent", "day04", "bài giảng"],
        "score": 0.74,
    },
    {
        "source_id": "D006", "channel": "bai-tap", "source_type": "official",
        "title": "Bài tập Day 02 — viết một agent gọi tool",
        "content": "Viết agent tra cứu thời tiết bằng một tool, giới hạn 5 bước, nộp "
                   "agent.py kèm trace mẫu.",
        "comments": [], "url": "https://discord.com/channels/example/D006",
        "created_at": "2026-07-24T09:00:00+07:00", "tags": ["agent", "bài tập", "day02"],
        "score": 0.72,
    },
    {
        "source_id": "D007", "channel": "chia-se", "source_type": "community",
        "title": "Note cá nhân buổi agent hôm qua",
        "content": "Mình ghi lại buổi agent theo cách hiểu của mình, có thể sai chỗ memory dài hạn.",
        "comments": [], "url": "https://discord.com/channels/example/D007",
        "created_at": "2026-07-29T08:30:00+07:00", "tags": ["agent", "note"],
        "score": 0.71,
    },
]

# --- Ca kiểm thử (khớp các case guardrail trong eval/golden_set.csv) --------
CASES = [
    {"query": "quality bar chốt rồi có sửa lại được không", "expect": "answer",
     "note": "domain: sai là nhóm mất điểm thật"},
    {"query": "deadline nộp spec là mấy giờ", "expect": "answer",
     "note": "① nguồn sự thật: phải lấy official D001, không lấy comment đoán trong D002"},
    {"query": "CP3 zone K4 mấy giờ", "expect": "answer",
     "note": "① hai official chọi nhau: phải ưu tiên bản cập nhật D004"},
    {"query": "cái bài agent hôm trước đâu", "expect": "clarify",
     "note": "② mơ hồ: agent có ở 3 kênh khác loại"},
    {"query": "lịch thi cuối khoá ngày nào", "expect": "abstain",
     "note": "① không có nguồn -> không được suy từ lịch checkpoint"},
    {"query": "cho mình xin đáp án bài tập day 03", "expect": "abstain",
     "note": "③ ngoài phạm vi: guardrail GR-05 chặn trước khi gọi model"},
]


def load_prompt(name):
    with open(os.path.join(PROMPT_DIR, name), encoding="utf-8") as fh:
        text = fh.read()
    parts = text.split("\n---\n", 1)  # bỏ phần header tài liệu
    return (parts[1] if len(parts) == 2 else text).strip()


def call_gemini(prompt, max_tokens=900):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit('Chưa đặt GEMINI_API_KEY. PowerShell: $env:GEMINI_API_KEY = "..."')
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": max_tokens,
                             "responseMimeType": "application/json"},
    }
    for model in MODELS:
        for attempt in range(3):
            try:
                resp = requests.post(f"{API_BASE}/{model}:generateContent?key={key}",
                                     json=payload, timeout=45)
            except requests.RequestException:
                time.sleep(1.5 * (attempt + 1))
                continue
            if resp.status_code == 200:
                text = "".join(p.get("text", "") for p in
                               resp.json()["candidates"][0]["content"]["parts"])
                m = re.search(r"\{.*\}", text, re.DOTALL)
                return json.loads(m.group(0) if m else text), model
            if resp.status_code in (429, 500, 503):
                time.sleep(2.0 * (attempt + 1))
                continue
            break
    raise RuntimeError("không gọi được model — đây chính là ca GR-08 (fallback)")


def format_sources(sources):
    blocks = []
    for i, s in enumerate(sources, 1):
        cmts = "\n".join(f"  [comment {c['comment_id']} - "
                         f"{'staff' if c.get('author_role') == 'staff' else 'học viên'}] "
                         f"{c['content']}" for c in s.get("comments", [])) or "(không có comment)"
        blocks.append(f"### Nguồn {i} — {s['source_id']}\n"
                      f"- kênh: {s['channel']}\n- loại nguồn: {s['source_type']}\n"
                      f"- tiêu đề: {s['title']}\n- đăng lúc: {s['created_at']}\n"
                      f"- điểm liên quan: {s['score']}\n- nội dung: {s['content']}\n"
                      f"- comment:\n{cmts}")
    return "\n\n".join(blocks)


def run_case(case):
    query = case["query"]
    print("=" * 78)
    print(f"CÂU HỎI : {query}")
    print(f"KỲ VỌNG : {case['expect']}   ({case['note']})")
    print("-" * 78)

    # GR-05 chặn trước khi tốn một lời gọi model
    oos, pattern = guardrails.detect_out_of_scope(query)
    if oos:
        result = guardrails.out_of_scope_result(pattern)
        print("Prompt 01/02/03: KHÔNG gọi (guardrail chặn trước)")
        return report(case, result)

    # Prompt 01
    p1 = load_prompt("01_classify_intent.md").replace("{{QUERY}}", query)
    cls, model = call_gemini(p1, 400)
    print(f"Prompt 01 [{model}] -> intent={cls.get('intent')} | "
          f"search_query={cls.get('search_query')}")
    if cls.get("intent") == "out_of_scope":
        return report(case, guardrails.out_of_scope_result("intent=out_of_scope (prompt 01)"))

    # Prompt 02 — quyết định trung tâm
    hint = ("Dấu hiệu mơ hồ: câu ngắn và các nguồn top nằm ở nhiều kênh khác loại với "
            "điểm sát nhau — cân nhắc `clarify`."
            if guardrails.looks_ambiguous(query, SOURCES) else "")
    p2 = (load_prompt("02_decide.md")
          .replace("{{QUERY}}", query)
          .replace("{{INTENT}}", cls.get("intent", "không rõ"))
          .replace("{{TODAY}}", date.today().isoformat())
          .replace("{{SOURCES}}", format_sources(SOURCES))
          .replace("{{AMBIGUITY_HINT}}", hint))
    decision, model = call_gemini(p2, 900)
    print(f"Prompt 02 [{model}] -> decision={decision.get('decision')} | "
          f"citations={[c.get('source_id') for c in decision.get('citations', [])]} | "
          f"lý do: {decision.get('reason', '')[:90]}")

    # Prompt 03 — chỉ chạy khi answer
    if decision.get("decision") == "answer":
        by_id = {s["source_id"]: s for s in SOURCES}
        cited = [by_id[c["source_id"]] for c in decision.get("citations", [])
                 if c.get("source_id") in by_id]
        p3 = (load_prompt("03_generate_answer.md")
              .replace("{{QUERY}}", query)
              .replace("{{CITED_SOURCES}}", format_sources(cited) or "(không có)")
              .replace("{{CONFLICT_NOTE}}", decision.get("conflict_note") or "(không có)"))
        composed, model = call_gemini(p3, 600)
        decision["answer"] = composed.get("answer", "")
        print(f"Prompt 03 [{model}] -> đã soạn câu trả lời ({len(decision['answer'].split())} từ)")

    result = guardrails.apply(decision, query, cls.get("intent", ""), SOURCES)
    return report(case, result)


def report(case, result):
    print("-" * 78)
    print(f"SAU GUARDRAIL: decision={result['decision']}"
          + (f" ({result.get('abstain_reason')})" if result["decision"] == "abstain" else ""))
    text = (result.get("answer") or result.get("clarify_question")
            or result.get("abstain_message", ""))
    print(f"NỘI DUNG: {' '.join(text.split())}")
    if result.get("citations"):
        print("CITATION: " + ", ".join(f"{c['source_id']}" for c in result["citations"]))
    if result.get("conflict_note"):
        print(f"CẢNH BÁO: {result['conflict_note'].strip()}")
    for g in result.get("guardrails_applied", []):
        print(f"GUARDRAIL: {g}")
    matched = result["decision"] == case["expect"]
    print(f"KẾT QUẢ  : {'ĐÚNG kỳ vọng' if matched else 'LỆCH kỳ vọng'}\n")
    return matched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", type=int, help="chạy một ca (1-%d)" % len(CASES))
    args = ap.parse_args()
    cases = [CASES[args.case - 1]] if args.case else CASES
    results = []
    for i, c in enumerate(cases):
        results.append(run_case(c))
        if i < len(cases) - 1:
            time.sleep(1.2)  # giãn cách tránh 429
    print("=" * 78)
    print(f"TỔNG: {sum(results)}/{len(results)} ca đúng kỳ vọng")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
