# Prompt & Guardrail — Discord Knowledge Finder

Owner: **Nguyễn Việt Phong — 2A202601975** (vai trò: Prompt, Guardrail).
Phạm vi file này: 3 prompt + tầng guardrail + cách kiểm chứng. Retriever, AI engine, eval runner thuộc phần việc của thành viên khác (xem `PHAN_CONG.md`).

## 1. Bảng prompt

| # | File | Chạy khi nào | Input | Output | Vì sao tách riêng |
|---|---|---|---|---|---|
| 01 | [`01_classify_intent.md`](01_classify_intent.md) | Trước retrieval | câu hỏi thô | `intent`, `search_query` (đã sửa lỗi gõ + mở rộng viết tắt), `missing_info`, `logistics_topic` | `intent` quyết định luật guardrail nào được bật; `search_query` cứu các truy vấn gõ sai/viết tắt |
| 02 | [`02_decide.md`](02_decide.md) | Sau retrieval — **quyết định trung tâm của lát cắt** | câu hỏi + intent + top nguồn | `decision` (answer/clarify/abstain), `citations`, `clarify_question`, `abstain_reason`, `abstain_message`, `conflict_note`, `reason` | quyết định là thứ bị chấm và bị eval; tách ra thì fail biết ngay là chọn sai hành động hay viết sai nội dung |
| 03 | [`03_generate_answer.md`](03_generate_answer.md) | **Chỉ khi** decision = `answer` và đã qua guardrail | câu hỏi + đúng các nguồn đã được chọn | `answer` ≤80 từ có `[Dxxx]` | không có bước nào được sinh văn bản khi chưa có căn cứ |

Quy ước chung của cả 3 prompt: chỉ trả JSON; cấm dùng kiến thức ngoài nguồn được cấp; nghi ngờ thì chọn hành động thận trọng hơn.

## 2. Bảng guardrail

Code: [`../guardrails.py`](../guardrails.py). Nguyên tắc gốc: **guardrail chỉ được làm quyết định thận trọng hơn, không bao giờ nới lỏng** — không có đường nào biến `abstain` thành `answer`.

| Mã | Luật | Kích hoạt khi | Hành vi | Lớp chỗ khó |
|---|---|---|---|---|
| GR-01 | Không citation thì không trả lời | `decision=answer` mà `citations` rỗng | → `abstain(no_source)` | ① nguồn sự thật |
| GR-02 | Citation phải có thật | model trả `source_id` không nằm trong nguồn đã tra | loại citation đó (chống bịa nguồn) | ① |
| GR-03 | Logistics chỉ tin nguồn official | câu hỏi deadline/lịch/nộp bài/điểm/quy định | không có nguồn `official` → `abstain(not_official)`; có official → bỏ hết citation `community` | ①, ④ |
| GR-04 | Sàn bằng chứng | điểm nguồn tốt nhất < `MIN_EVIDENCE_SCORE` (0.62) | → `abstain(low_confidence)` | ② mơ hồ |
| GR-05 | Chặn ngoài phạm vi trước khi gọi model | khớp `OUT_OF_SCOPE_PATTERNS` (DM/kênh riêng, thông tin cá nhân, đáp án bài tập, điểm cá nhân, làm hộ bài) | từ chối gọn + chỉ hướng hợp lệ, **không tốn lời gọi LLM** | ③ ngoài phạm vi |
| GR-06 | Dán nhãn nguồn cộng đồng | answer có trích nguồn `community` | thêm câu "đây là chia sẻ của học viên khác, không phải quy định" nếu model quên | ④ đặc thù domain |
| GR-07 | Cảnh báo bản cập nhật | tồn tại thông báo `official` mới hơn, tự nhận là bản cập nhật, trùng tag với nguồn đang trích | thêm `conflict_note` chỉ ra bản mới | ① |
| GR-08 | LLM lỗi thì không generate | timeout/429/JSON hỏng | `abstain(llm_unavailable)` + hiện top 3 nguồn để user tự kiểm | failure hệ thống |
| GR-09 | Hỏi lại đúng một câu | `decision=clarify` | cắt còn câu hỏi đầu tiên; clarify rỗng → `abstain` | ② |
| GR-10 | Câu trả lời ngắn | answer > 80 từ | cắt còn 80 từ | ④ |
| GR-11 | Abstain không được im lặng | `abstain` mà thiếu `abstain_message` | điền thông điệp mặc định theo lý do | ③, ④ |

Ngưỡng chính sách nằm ở đầu `guardrails.py`: `MIN_EVIDENCE_SCORE`, `AMBIGUITY_MAX_WORDS`, `AMBIGUITY_SCORE_GAP`, `MAX_ANSWER_WORDS`, `LOGISTICS_KEYWORDS`, `OUT_OF_SCOPE_PATTERNS`.

## 3. Hợp đồng với AI engine

```python
import guardrails

oos, pattern = guardrails.detect_out_of_scope(query)        # GR-05, gọi TRƯỚC LLM
if oos:
    return guardrails.out_of_scope_result(pattern)

hint = guardrails.looks_ambiguous(query, hits)               # gợi ý clarify cho prompt 02
...
result = guardrails.apply(result, query, intent, hits)       # GR-01..04, 06,07,09,10,11
# khi LLM lỗi:
result = guardrails.fallback_result(hits, str(err))          # GR-08
```

`hits`: list dict nguồn từ retriever, cần `source_id`, `source_type` (`official`/`community`), `channel`, `title`, `content`, `created_at` (ISO), `tags`, `score` (0..1).
`result`: JSON do prompt 02 (và 03) sinh ra.
`apply()` luôn trả thêm `guardrails_applied` — danh sách luật đã chạy, để ghi vào trace cho người chấm truy ngược.

## 4. Cách kiểm chứng phần này

| Kiểm gì | Lệnh | Kết quả gần nhất |
|---|---|---|
| 11 luật guardrail chạy đúng (không cần API) | `python codebase/src/guardrails.py` | **21 pass / 0 fail** (2026-07-30) |
| 3 prompt chạy thật trên Gemini + guardrail hậu kiểm | `python codebase/src/prompts/prompt_smoke_test.py` | **6/6 ca đúng kỳ vọng** — log nguyên văn: [`smoke_run_2026-07-30.md`](smoke_run_2026-07-30.md) |

Trước khi chạy smoke test cần đặt key: `$env:GEMINI_API_KEY = "..."` (PowerShell). Key **không** được commit vào repo.

6 ca trong smoke test khớp với các case guardrail mình đã thêm vào `eval/golden_set.csv` (P001–P010) để Ngô Quang Anh chạy eval chính thức trên snapshot thật của nhóm.

## 5. Điều đã sửa sau khi test (ghi lại để không quên lý do)

| Phát hiện | Sửa gì |
|---|---|
| Prompt 02 ra `abstain` nhưng không có lời nhắn → user nhận màn hình trống | Thêm trường `abstain_message` vào prompt 02 **và** luật GR-11 điền bản mặc định khi model quên |
| Prompt gộp "quyết định + soạn câu trả lời" làm khó truy nguyên nhân khi fail | Tách thành prompt 02 (quyết định) và prompt 03 (soạn câu), khớp gợi ý trong post chia sẻ D002 của khoá |
| Câu hỏi ngoài phạm vi vẫn tốn 1 lời gọi LLM và có nguy cơ model "chiều" user | GR-05 chặn bằng regex **trước** khi gọi model |
