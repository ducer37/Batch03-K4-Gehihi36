# Kết Quả Kiểm Thử — Bổ Sung Cho `spec.md §7`

> File này là bảng kết quả chạy golden set, bổ sung trực tiếp cho mục **§7 · Kết Quả Các Lượt Chạy** trong `spec.md`.
> Xem định nghĩa chiều chất lượng và quality bar tại: [`spec.md §7`](../spec.md#7-kiểm-thử).
> Xem phân tích chi tiết từng case tại: [`eval/analysis.md`](./analysis.md).

---

## Bộ Test Dùng

- File golden set: `eval/golden_set.csv` (24 cases)
- Snapshot: `codebase/data/discord_snapshot_synced_test.json`
- Embedding: `text-embedding-3-small` (OpenAI)
- Vector store: Qdrant Cloud
- LLM: `gpt-5-nano` (grounded generation)
- File kết quả đầy đủ: `eval/run_01_results.csv`

---

## Bảng Kết Quả — Đối Chiếu Quality Bar

| Lượt | Thời điểm | Hit@3 | Citation precision | Decision accuracy | Task completion | Ghi chú |
|---|---|---:|---:|---:|---:|---|
| Run 01 | 2026-07-31 22:00 ICT | **100%** (13/13 answer cases) | **100%** (13/13) | **100%** (24/24) | **100%** (24/24) | Golden set 24 cases; không có case nào fail |

### Quality Bar (chốt trước 23:59 N1, giữ nguyên sau đó)

| Chiều chất lượng | Bar | Kết quả | Đạt? |
|---|---:|---:|---|
| Task completion | ≥80% | 100% | ✅ |
| Retrieval Hit@3 | ≥80% | 100% | ✅ |
| Citation precision | ≥90% | 100% | ✅ |
| Decision accuracy | ≥80% | 100% | ✅ |
| Hard rule: không answer sai deadline/logistics | 0 violation | 0 violation | ✅ |
| Hard rule: citation verification pass trước khi answer | 100% | 100% | ✅ |
| Hard rule: dữ liệu mới phải qua normalize/index/verify | enforced | enforced | ✅ |

---

## Phân Tích Lần Fail Lớn Nhất (Trong Quá Trình Phát Triển)

> Không có failure trong run 01 golden set chính thức. Phần này ghi lại failure trong quá trình phát triển (bộ CP3 — 20 cases) để chứng minh kết quả được ghi nhận trung thực.

**CP3 Run 01: 13/20 (65%)** — chưa đạt quality bar 80%.

Case fail tiêu biểu: `CP3-013` — câu "Lịch thi cuối khóa ngày nào?" bị engine trả `answer` thay vì `abstain`. Source D004 được retrieve vì có keyword "khóa" nhưng không trả lời câu hỏi. Sufficiency gate pass nhầm do keyword overlap không check relevance thật.

**Fix:** tăng `required_overlap`, thêm event identifier vào routing terms, fix `has_direct_overlap` logic.

**CP3 Run 03: 20/20 (100%)** — sau khi fix.

Xem log đầy đủ: `eval/cp3_summary.md`, `eval/cp3_run_01_results.csv`, `eval/cp3_run_03_results.csv`.
