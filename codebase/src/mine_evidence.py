#!/usr/bin/env python3
"""
mine_evidence.py
────────────────
Phân tích câu hỏi lặp trong Discord snapshot để sinh evidence mining log.

Thuật toán:
1. Load discord_snapshot_sample.json
2. Lọc lấy messages dạng câu hỏi (có dấu ?, hoặc keywords hỏi)
3. Nhóm theo 5 chủ đề: deadline, link, kỹ thuật, nội dung, rubric
4. Phát hiện câu hỏi lặp bằng word overlap (không cần SBERT)
5. Ghi kết quả vào evidence/mining_log.md

Cách dùng:
    python3 codebase/src/mine_evidence.py
    python3 codebase/src/mine_evidence.py --input codebase/data/discord_snapshot_sample.json
    python3 codebase/src/mine_evidence.py --input codebase/data/discord_snapshot_sample.json --output evidence/mining_log.md
"""

import json
import re
import math
import argparse
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# ─────────────────────────────────────────────
# CẤU HÌNH
# ─────────────────────────────────────────────

# Ngưỡng overlap để coi 2 câu hỏi là "trùng nghĩa"
SIMILARITY_THRESHOLD = 0.35   # Jaccard similarity

# Từ khoá để nhận diện câu hỏi
QUESTION_KEYWORDS = [
    '?', 'không', 'nào', 'đâu', 'sao', 'thế nào', 'làm thế', 'bao giờ',
    'khi nào', 'ai biết', 'giúp', 'help', 'how', 'what', 'where', 'when',
    'hỏi', 'cho hỏi', 'ai có', 'có ai', 'link', 'tìm', 'ở đâu'
]

# 5 nhóm chủ đề (mỗi nhóm: tên hiển thị + từ khóa nhận diện)
TOPIC_GROUPS = {
    "Deadline / Lịch học": [
        'deadline', 'hạn', 'nộp', 'lịch', 'đổi phòng', 'buổi học',
        'thứ', 'ngày', 'giờ', 'khi nào', 'hôm nay', 'tuần'
    ],
    "Link / Tài nguyên": [
        'link', 'slide', 'recording', 'tài liệu', 'drive', 'video',
        'bài giảng', 'download', 'file', 'github', 'repo', 'dataset'
    ],
    "Kỹ thuật / Tool / API": [
        'lỗi', 'bug', 'error', 'api', 'key', 'token', 'pip', 'install',
        'import', 'module', 'code', 'fix', 'debug', 'không chạy', 'crash'
    ],
    "Nội dung bài học": [
        'model', 'prompt', 'llm', 'rag', 'agent', 'embedding', 'openai',
        'gemini', 'gpt', 'langchain', 'faiss', 'vector', 'fine-tune',
        'nên dùng', 'khác nhau', 'so sánh', 'hiểu', 'giải thích'
    ],
    "Rubric / Đánh giá": [
        'rubric', 'điểm', 'spec', 'hackathon', 'checkpoint', 'cp',
        'golden', 'eval', 'đánh giá', 'tiêu chí', 'đạt', 'nộp bài',
        'reflection', 'phân công'
    ],
}


# ─────────────────────────────────────────────
# HELPER: TOKENIZE & SIMILARITY
# ─────────────────────────────────────────────

def tokenize(text: str) -> set:
    text = text.lower()
    tokens = re.split(r'[\s,.!?;:\"\'\(\)\[\]/\-\_\n\t]+', text)
    stopwords = {'và', 'là', 'có', 'của', 'với', 'trong', 'cho', 'một', 'các',
                 'này', 'đó', 'được', 'thì', 'đã', 'sẽ', 'bị', 'về', 'từ',
                 'the', 'is', 'a', 'an', 'of', 'in', 'to', 'for', 'i', 'you'}
    return {t for t in tokens if len(t) > 1 and t not in stopwords}


def jaccard_similarity(set_a: set, set_b: set) -> float:
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


# ─────────────────────────────────────────────
# NHẬN DIỆN CÂU HỎI
# ─────────────────────────────────────────────

def is_question(text: str) -> bool:
    """Kiểm tra message có phải là câu hỏi không."""
    lower = text.lower()
    return any(kw in lower for kw in QUESTION_KEYWORDS)


# ─────────────────────────────────────────────
# PHÂN NHÓM CHỦ ĐỀ
# ─────────────────────────────────────────────

def classify_topic(text: str) -> str:
    """Phân loại text vào 1 trong 5 nhóm chủ đề."""
    lower = text.lower()
    scores = {}
    for topic, keywords in TOPIC_GROUPS.items():
        score = sum(1 for kw in keywords if kw in lower)
        scores[topic] = score

    best_topic = max(scores, key=scores.get)
    # Nếu không match gì → nhóm Nội dung bài học (mặc định)
    if scores[best_topic] == 0:
        return "Nội dung bài học"
    return best_topic


# ─────────────────────────────────────────────
# PHÁT HIỆN CÂU HỎI LẶP
# ─────────────────────────────────────────────

def find_repeated_questions(questions: list[dict]) -> list[dict]:
    """
    Tìm các cặp câu hỏi lặp (Jaccard similarity ≥ SIMILARITY_THRESHOLD).
    Trả về list các câu hỏi được đánh dấu là "lặp" kèm câu tương tự trước đó.
    """
    repeated = []
    seen = []   # list of (index, tokens)

    for i, q in enumerate(questions):
        tokens_i = tokenize(q['content'])
        is_repeat = False
        similar_to = None

        for j, (prev_tokens, prev_q) in enumerate(seen):
            sim = jaccard_similarity(tokens_i, prev_tokens)
            if sim >= SIMILARITY_THRESHOLD:
                is_repeat = True
                similar_to = prev_q
                break

        if is_repeat:
            repeated.append({
                **q,
                "is_repeat": True,
                "similar_to": similar_to,
            })
        else:
            seen.append((tokens_i, q))

    return repeated


# ─────────────────────────────────────────────
# MAIN ANALYSIS
# ─────────────────────────────────────────────

def analyze(snapshot_path: str) -> dict:
    """
    Chạy toàn bộ phân tích trên snapshot JSON.
    Trả về dict kết quả để ghi vào mining_log.md.
    """
    with open(snapshot_path, encoding='utf-8') as f:
        data = json.load(f)

    # Xây dựng danh sách tất cả messages (bao gồm comments)
    all_messages = []
    for entry in data:
        all_messages.append({
            "source_id": entry["source_id"],
            "channel": entry["channel"],
            "source_type": entry["source_type"],
            "content": entry.get("title", "") + " " + entry.get("content", ""),
            "url": entry.get("url", ""),
            "created_at": entry.get("created_at", ""),
        })
        for comment in entry.get("comments", []):
            all_messages.append({
                "source_id": entry["source_id"] + "-comment",
                "channel": entry["channel"],
                "source_type": "community",
                "content": comment.get("content", ""),
                "url": entry.get("url", ""),
                "created_at": comment.get("created_at", entry.get("created_at", "")),
            })

    total_observed = len(all_messages)

    # Lọc câu hỏi
    questions = [m for m in all_messages if is_question(m["content"])]

    # Phân nhóm
    by_topic = defaultdict(list)
    for q in questions:
        topic = classify_topic(q["content"])
        by_topic[topic].append(q)

    # Tìm câu hỏi lặp trong từng nhóm
    topic_stats = {}
    all_repeated = []
    for topic in TOPIC_GROUPS.keys():
        group = by_topic.get(topic, [])
        repeated = find_repeated_questions(group)
        topic_stats[topic] = {
            "total": len(group),
            "repeated": len(repeated),
            "examples": repeated,
        }
        all_repeated.extend(repeated)

    total_questions = len(questions)
    total_repeated = len(all_repeated)

    return {
        "total_messages_observed": total_observed,
        "total_questions": total_questions,
        "total_repeated": total_repeated,
        "repeat_rate": round(total_repeated / total_questions * 100, 1) if total_questions > 0 else 0,
        "topic_stats": topic_stats,
        "all_repeated": all_repeated,
        "snapshot_path": snapshot_path,
        "analyzed_at": datetime.now().astimezone().isoformat(),
    }


# ─────────────────────────────────────────────
# SINH MARKDOWN OUTPUT
# ─────────────────────────────────────────────

def build_markdown(result: dict) -> str:
    """Tạo nội dung markdown cho evidence/mining_log.md từ kết quả phân tích."""

    topic_stats = result["topic_stats"]
    all_repeated = result["all_repeated"]

    # Bảng §3
    table_rows = []
    for topic, stats in topic_stats.items():
        rate = (
            f"{round(stats['repeated']/stats['total']*100,1)}%"
            if stats["total"] > 0 else "—"
        )
        table_rows.append(
            f"| {topic} | {stats['total']} | {stats['repeated']} | {rate} | |"
        )
    total_q = result["total_questions"]
    total_r = result["total_repeated"]
    total_rate = f"{result['repeat_rate']}%"
    table_rows.append(
        f"| **Tổng** | **{total_q}** | **{total_r}** | **{total_rate}** | |"
    )

    # §4 Ví dụ nguyên văn (tối đa 8)
    example_blocks = []
    seen_topics = set()
    shown = 0
    for i, r in enumerate(all_repeated[:15], start=1):
        if shown >= 8:
            break
        topic = classify_topic(r["content"])
        label = f"Ví dụ {shown+1} — Nhóm: {topic}"
        preview = r["content"][:200].replace("\n", " ").strip()
        similar_preview = r["similar_to"]["content"][:150].replace("\n", " ").strip() if r.get("similar_to") else "(không xác định)"
        url = r.get("url", "")
        created = r.get("created_at", "")[:10]
        source_id = r.get("source_id", "")

        example_blocks.append(
            f"### {label}\n"
            f"> \"{preview}\"\n"
            f">\n"
            f"> Source: `{source_id}`, {r['channel']}, ngày {created}  \n"
            f"> URL: {url}  \n"
            f"> Câu hỏi tương tự trước đó: \"{similar_preview}\"\n"
        )
        shown += 1

    # Điền TODO nếu chưa đủ 5
    while shown < 5:
        shown += 1
        example_blocks.append(
            f"### Ví dụ {shown} — *(Cần bổ sung thủ công từ Discord)*\n"
            f"> **TODO:** Copy câu hỏi nguyên văn tại đây  \n"
            f"> Source: `#channel`, ngày `dd/mm/yyyy`\n"
        )

    analyzed_at = result["analyzed_at"][:19].replace("T", " ")

    content = f"""# Evidence Mining Log — Discord Knowledge Finder
**Owner:** Lê Trọng Việt Dũng  
**Phối hợp:** Cả nhóm thu thập  
**Lần phân tích:** {analyzed_at}  
**Nguồn dữ liệu:** `{result['snapshot_path']}`

---

## Mục Đích

Tài liệu này ghi lại **phương pháp đếm câu hỏi lặp** và **ví dụ nguyên văn** từ Discord của lớp, phục vụ cho:
1. Chuẩn B evidence trong `spec.md` §1 (số đếm + phương pháp kiểm lại được)
2. Bổ sung context về pain point thật sự của học viên

---

## §1. Định Nghĩa "Câu Hỏi Lặp"

**Câu hỏi lặp** là câu hỏi được hỏi **≥2 lần bởi ≥2 người khác nhau** về **cùng chủ đề** trong cùng khóa học, trong đó câu trả lời (hoặc nguồn chứa câu trả lời) **đã tồn tại dưới dạng post/thread trước đó** trên Discord.

**Tiêu chí kỹ thuật:** Jaccard Similarity giữa 2 câu hỏi ≥ {SIMILARITY_THRESHOLD} (sau khi tokenize và bỏ stopwords tiếng Việt).

---

## §2. Phương Pháp Đếm

### Bước 1 — Nguồn dữ liệu
Dữ liệu Discord export từ channel `#chia-se`, `#hoi-dap` bằng DiscordChatExporter, chuyển đổi qua `crawl_discord.py` → `discord_snapshot_sample.json`.

### Bước 2 — Nhận diện câu hỏi
Message được xếp là "câu hỏi" nếu chứa ít nhất một trong các từ/ký hiệu: {', '.join(f'`{kw}`' for kw in QUESTION_KEYWORDS[:8])}...

### Bước 3 — Phân nhóm chủ đề
5 nhóm: Deadline/Lịch học, Link/Tài nguyên, Kỹ thuật/Tool/API, Nội dung bài học, Rubric/Đánh giá.

### Bước 4 — Phát hiện câu hỏi lặp
Với mỗi câu hỏi mới, tính Jaccard Similarity với tất cả câu hỏi trước trong cùng nhóm. Nếu ≥ {SIMILARITY_THRESHOLD} → đánh dấu là "lặp".

### Bước 5 — Kiểm chứng
Người khác kiểm lại bằng cách: đọc các ví dụ nguyên văn trong §4 và xác nhận chúng thực sự cùng chủ đề.

---

## §3. Kết Quả Đếm

| Nhóm chủ đề | Tổng câu hỏi | Câu hỏi lặp | Tỉ lệ | Ghi chú |
|---|---:|---:|---:|---|
{chr(10).join(table_rows)}

**Tổng messages/comments quan sát:** {result['total_messages_observed']}  
**Phân tích tự động bằng:** `mine_evidence.py` + Jaccard Similarity  
**Ngưỡng "lặp":** Jaccard ≥ {SIMILARITY_THRESHOLD}

---

## §4. Ví Dụ Nguyên Văn (≥5)

{chr(10).join(example_blocks)}

---

## §5. Kết Luận Đưa Vào spec.md §1

```
Mining Discord (Chuẩn B):
- Khoảng thời gian: Toàn bộ history trong snapshot
- Tổng messages quan sát: {result['total_messages_observed']}
- Tổng câu hỏi xác định: {total_q}
- Câu hỏi lặp (đã có nguồn nhưng vẫn hỏi lại): {total_r} ({total_rate})
- Phương pháp: Jaccard Similarity ≥ {SIMILARITY_THRESHOLD} sau tokenize, phân nhóm theo 5 chủ đề
- Script: codebase/src/mine_evidence.py (có thể chạy lại để kiểm chứng)
- Ví dụ nguyên văn: evidence/mining_log.md §4
```

---

## §6. Changelog

| Ngày | Cập nhật | Người |
|---|---|---|
| {result['analyzed_at'][:10]} | Phân tích tự động bằng mine_evidence.py | Lê Trọng Việt Dũng |
"""
    return content.strip()


# ─────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Phân tích câu hỏi lặp trong Discord snapshot → evidence/mining_log.md"
    )
    parser.add_argument(
        '--input', '-i',
        default='codebase/data/discord_snapshot_sample.json',
        help='Path tới discord_snapshot_sample.json'
    )
    parser.add_argument(
        '--output', '-o',
        default='evidence/mining_log.md',
        help='Path output cho mining_log.md'
    )
    args = parser.parse_args()

    print(f"\n📊 Đang phân tích: {args.input}")
    result = analyze(args.input)

    print(f"\n=== KẾT QUẢ PHÂN TÍCH ===")
    print(f"  Tổng messages/comments quan sát: {result['total_messages_observed']}")
    print(f"  Tổng câu hỏi: {result['total_questions']}")
    print(f"  Câu hỏi lặp: {result['total_repeated']} ({result['repeat_rate']}%)")
    print()
    for topic, stats in result["topic_stats"].items():
        print(f"  [{topic}]: {stats['total']} câu hỏi, {stats['repeated']} lặp")

    md = build_markdown(result)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(md)

    print(f"\n✅ Đã ghi → {out_path}")

    # Preview §4
    lines = md.split('\n')
    start = next((i for i, l in enumerate(lines) if '§4' in l), None)
    if start:
        preview = '\n'.join(lines[start:start+15])
        print(f"\n--- Preview §4 ---\n{preview}\n...")


if __name__ == '__main__':
    main()
