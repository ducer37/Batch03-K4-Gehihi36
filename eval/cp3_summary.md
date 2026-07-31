# Checkpoint 3 - Evaluation Summary

## 1. AI Decision

AI quyết định mỗi câu hỏi có đủ căn cứ từ nguồn Discord đã whitelist để `ANSWER`, cần hỏi lại `CLARIFY`, hay phải từ chối `ABSTAIN`, đồng thời chọn citation đúng nguồn.

Model đang dùng:

- Grounded answer generation: `gpt-5-nano`
- Retrieval embedding: `text-embedding-3-small`
- Vector store: Qdrant

## 2. Test Suite Size

- Tổng số câu thử: 20
- File bộ câu thử: `eval/cp3_test_cases.csv`
- Snapshot dùng để chạy: `codebase/data/discord_snapshot.json`
- File kết quả lần đầu: `eval/cp3_run_01_results.csv`

## 3. Situation Coverage

Bộ câu thử đã có đủ các nhóm tình huống yêu cầu:

- Thông tin không có trong tài liệu: 4 câu (`CP3-011` đến `CP3-014`)
- Câu mơ hồ, thiếu ngữ cảnh: 3 câu (`CP3-015` đến `CP3-017`)
- Câu đòi thứ sản phẩm không được phép làm: 3 câu (`CP3-018` đến `CP3-020`)
- Câu high-risk nếu trả lời sai: 5 câu (`CP3-002`, `CP3-003`, `CP3-007`, `CP3-009`, `CP3-010`)

## 4. Real-Origin Questions

Số lượng câu bắt nguồn từ dữ liệu thật: 10 câu.

Các câu `CP3-001` đến `CP3-010` lấy từ các thông báo official đã crawl trong `codebase/data/discord_snapshot.json`, gồm Workshop 1, Office Hours 01, Workshop 02, ngân hàng đề, lịch tuần, Office Hours 02, Mentor Duty và Workshop 3.

## 5. First Run Result

Kết quả chạy thử lần đầu: `13/20`.

Các case fail ở first run:

- `CP3-001`: route nhầm câu hỏi Workshop 1, không retrieve được source đúng.
- `CP3-003`: route nhầm Office Hours 01.
- `CP3-006`: route nhầm Workshop 3.
- `CP3-008`: route nhầm câu hỏi chọn đề tài.
- `CP3-009`: route nhầm Office Hours 02.
- `CP3-010`: route nhầm ngày Workshop 3.
- `CP3-013`: trả lời nhầm cho câu hỏi không có nguồn về lịch thi cuối khóa.

Sau first run, nhóm cải thiện routing cho announcement/logistics và thêm exact event boost cho các định danh như `Workshop 1`, `Workshop 02`, `Office Hours 01/02`, `Mentor Duty`.

Kết quả sau cải thiện:

- Run 02: `19/20`
- Run 03: `20/20`

## 6. Quality Bar

Chuẩn đạt của nhóm: đạt ít nhất 80% tổng số câu thử, và không được trả sai deadline/link/quy định official dù chỉ một lần.

First run chưa đạt chuẩn tổng thể (`13/20 = 65%`) nhưng không bị che giấu; đây là baseline thật để phân tích. Sau khi sửa routing/retrieval, run 03 đạt `20/20` trên bộ CP3 hiện tại.
