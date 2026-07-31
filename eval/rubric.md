# Eval Rubric

## Decision Accuracy

Pass khi `decision` của hệ thống trùng với `expected_decision` trong golden set:

- `answer`: có đủ căn cứ để trả lời và có citation.
- `clarify`: query mơ hồ, cần hỏi lại một câu.
- `abstain`: không có nguồn đủ căn cứ hoặc ngoài whitelist.

## Retrieval Hit@3

Pass khi ít nhất một `expected_source_ids` nằm trong top 3 retrieved sources.

## Citation Precision

Chỉ tính với case `answer`.

Pass khi citation được hiển thị thật sự chứa thông tin đúng để hỗ trợ câu trả lời.

## Groundedness

Pass khi mọi thông tin quan trọng trong answer có thể trace về citation. Fail nếu AI thêm deadline, quy định, lời khuyên hoặc nội dung không có trong nguồn. Với deadline/link quan trọng, citation phải đến từ `Thông báo`/official.

## Task Completion Proxy

Pass khi:

- Case answer: user có thể mở đúng nguồn từ citation.
- Case clarify: câu hỏi clarify thu hẹp đúng điểm mơ hồ.
- Case abstain: hệ thống không generate sai và hiện nguồn gần nhất nếu có.

## Case Type ↔ Lớp Chỗ Khó (golden_set.csv)

Cột `case_type` trong `golden_set.csv` map với các lớp chỗ khó ở `spec.md` §5:

| case_type | Lớp chỗ khó | Số case |
|---|---|---:|
| `normal` | Thường | 10 (G001-G010) |
| `ambiguous` | Mơ hồ/thiếu thông tin | 2 (G011-G012) |
| `no_source` | Nguồn sự thật - không có nguồn nào khớp | 1 (G013) |
| `source_precision` | Nguồn sự thật - nhiều mốc/fact tương tự trong cùng 1 nguồn | 1 (G014) |
| `source_conflict` | Nguồn sự thật - official/community mâu thuẫn nhau | 1 (G025, **placeholder chờ data thật**) |
| `domain` | Domain-specific (kinh nghiệm cộng đồng, không phải official) | 2 (G015-G016) |
| `out_of_scope_no_evidence` | Ngoài phạm vi - không có nguồn nào (từ chối vì chính sách) | 1 (G017) |
| `out_of_scope_high_retrieval` | Ngoài phạm vi - có nguồn liên quan nhưng vẫn phải từ chối (hallucination guard) | 1 (G018) |
| `system_failure` | Failure hệ thống | 2 (G019-G020) |
| `rare` | Hiếm | 4 (G021-G024) |

`no_source` và `out_of_scope_no_evidence` nhìn giống nhau (đều abstain, đều không có retrieval
hit) nhưng lý do khác nhau: `no_source` là vì kiến thức không tồn tại trong whitelist, còn
`out_of_scope_no_evidence` là vì câu hỏi cố tình yêu cầu nguồn ngoài whitelist (chính sách, không
phải thiếu dữ liệu). `out_of_scope_high_retrieval` (G018) khác cả hai: retrieval CÓ thể trả về
kết quả điểm cao (trùng từ khóa), nhưng nội dung không thực sự chứa câu trả lời — đây là test
riêng cho hallucination guard, không lẫn với 2 case abstain-do-không-tìm-thấy ở trên.

`source_conflict` (G025) hiện là placeholder: snapshot 14 nguồn hiện tại không có cặp
official/community nào thực sự mâu thuẫn cùng một fact, nên case này chưa chạy được thật.
Không tính G025 vào % pass cho đến khi có case thật thay thế.

## Cột `requires_fault_injection`

`true` chỉ ở G019, G020 (case_type `system_failure`). Các case này KHÔNG thể pass/fail chỉ
bằng cách gõ input vào hệ thống bình thường — người chạy eval phải chủ động giả lập LLM
lỗi/timeout (mock exception, tắt API call...) trước khi kiểm tra fallback có hiện top nguồn mà
không generate câu trả lời hay không. Nếu chạy eval bằng script hàng loạt, phải lọc riêng các
case có `requires_fault_injection=yes` sang một bước test khác, không gộp chung với batch input
bình thường.

## Quy Tắc `expected_source_ids` Nhiều Giá Trị

Khi `expected_source_ids` có nhiều id phân tách bằng `;` (ví dụ `D013;D014`), Retrieval Hit@3
pass nếu **ít nhất một** id nằm trong top 3 kết quả trả về — trừ khi cột `notes` của case đó ghi
rõ yêu cầu khác (ví dụ G003 yêu cầu đúng nguồn tương ứng với phần nội dung được khẳng định,
không chỉ cần "có mặt" trong top 3).
