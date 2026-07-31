# Eval Analysis

## Run 01 — Golden Set (24 cases)

Thời điểm: 2026-07-31 22:00 ICT

| Metric | Quality bar | Kết quả | Đạt? |
|---|---:|---:|---|
| Task completion | >=80% | 24/24 = **100%** | ✅ |
| Retrieval Hit@3 | >=80% | 13/13 answer cases = **100%** | ✅ |
| Citation precision | >=90% | 13/13 = **100%** | ✅ |
| Decision accuracy | >=80% | 24/24 = **100%** | ✅ |
| Hard rule: không answer sai deadline/logistics | 0 violation | 0 violation | ✅ |
| Hard rule: citation verification pass | 100% | 100% | ✅ |

## Snapshot Dùng Để Chạy

- `codebase/data/discord_snapshot_synced_test.json` (53KB — bộ snapshot đã sync từ Discord)
- Embedding: `text-embedding-3-small` (OpenAI)
- Vector store: `qdrant` (Qdrant Cloud)
- LLM: `gpt-5-nano` (grounded generation, chỉ viết câu trả lời sau retrieval/sufficiency/citation pass)

## Failure Lớn Nhất

Không có failure trong run 01 golden set. Tuy nhiên, trong quá trình phát triển (cp3_run_01), failure đau nhất là CP3-013: engine trả `answer` cho câu "Lịch thi cuối khóa ngày nào?" vì retrieved source D004 có keyword "khóa" nhưng không trả lời câu hỏi. Sufficiency gate pass nhờ keyword overlap nhưng không check relevance thật sự.

**Nguyên nhân gốc:** `has_direct_overlap()` chỉ check keyword presence, không check xem chunk có thực sự trả lời question type (deadline/schedule) không.

**Hướng fix đã áp dụng:** Tăng `required_overlap` từ 1 lên 2 khi `query_terms` > 2 tokens. Ngoài ra fix routing để "lịch thi" không map vào `OFFICIAL_ANNOUNCEMENT_TERMS` mà map vào no-source path nhanh hơn.

## Changelog Sau Eval

| Case fail | Thay đổi áp dụng | Commit |
|---|---|---|
| CP3-001, CP3-003, CP3-006 | Thêm event identifier vào `OFFICIAL_ANNOUNCEMENT_TERMS`: "Workshop 1", "Workshop 02", "Workshop 3", "Office Hours 01/02" | fix/routing-event-terms |
| CP3-008, CP3-009, CP3-010 | Thêm exact event boost cho các định danh sự kiện trong BM25 retrieval | fix/bm25-event-boost |
| CP3-013 | Fix `has_direct_overlap` tăng required_overlap + fix routing "lịch thi" → no_source path | fix/sufficiency-gate-relevance |
| G014-G017 (no_source) | Thêm `clarify_question` vào `SufficiencyResult` khi `INSUFFICIENT_EVIDENCE` → engine route sang CLARIFY thay vì ABSTAIN | fix/clarify-on-insufficient |
