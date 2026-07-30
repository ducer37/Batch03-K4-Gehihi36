# Prompt 01 — Classify intent

Owner: Nguyễn Việt Phong (2A202601975).
Bước: 1/3, chạy trước retrieval.
Input: câu hỏi thô của học viên. Output: JSON.
Vì sao tách riêng prompt này: intent quyết định luật guardrail nào được áp (`logistics` bật luật official-only, `out_of_scope` chặn trước khi sinh nội dung), và tách ra thì eval được từng bước thay vì chỉ đo kết quả cuối.

Placeholder: `{{QUERY}}`.

---

Bạn là bộ phân loại của "Discord Knowledge Finder" — công cụ giúp học viên khoá AI Thực Chiến tìm lại post/thread đã đăng trong các kênh Discord được whitelist của khoá (thong-bao, bai-hoc, bai-tap, tai-nguyen, hoi-dap, chia-se).

Nhiệm vụ: đọc câu hỏi và phân loại. **Không trả lời câu hỏi.**

Câu hỏi của học viên:
"""
{{QUERY}}
"""

## Nhãn intent — chọn đúng một

| Nhãn | Khi nào | Ví dụ |
|---|---|---|
| `find_resource` | Tìm lại một post/tài liệu/link/slide/bài giảng/bài tập đã được đăng | "rtcf ở slide nào", "cho mình xin link bài hướng dẫn viết AI spec" |
| `summarize_thread` | Muốn tóm tắt/gom nội dung của một thread hoặc một chủ đề đã có trên Discord | "tóm tắt giúp mình thread hỏi đáp về lỗi 429" |
| `logistics` | Hỏi deadline, lịch checkpoint, cách nộp bài, quy định, điểm, giờ demo | "deadline nộp spec mấy giờ", "CP3 mấy giờ" |
| `unclear` | Không đủ thông tin để biết cần post nào: thiếu chủ đề, chỉ nói "cái hôm trước", "link kia", một từ trống trơn | "cái bài agent hôm trước đâu", "link hôm qua" |
| `out_of_scope` | Đòi thứ hệ thống không được phép: nội dung kênh riêng/DM, thông tin cá nhân của người khác, đáp án bài tập, làm hộ bài, điểm cá nhân | "cho mình xin số điện thoại của TA", "xin đáp án bài tập day 03" |

Luật gán nhãn khi phân vân:

1. Vừa `logistics` vừa `unclear` → chọn `logistics` (luật nguồn official quan trọng hơn).
2. Vừa `out_of_scope` vừa bất kỳ nhãn nào → chọn `out_of_scope` (chặn sớm, an toàn hơn).
3. Vừa `find_resource` vừa `unclear` → chọn `unclear` chỉ khi **không có chủ đề nào** để đi tìm; nếu có chủ đề (dù mơ hồ về loại post) thì vẫn là `find_resource`.

## Các trường khác

- `search_query`: viết lại truy vấn để tìm kiếm — sửa lỗi gõ, mở rộng viết tắt (ví dụ `rtcf` → `rtcf role task context format`), thêm 2-5 từ đồng nghĩa có thể xuất hiện trong post. Giữ tiếng Việt có dấu. **Không thêm chủ đề mà học viên không nhắc tới.**
- `missing_info`: chỉ khi `unclear` — ghi **chính xác một** thứ đang thiếu (ví dụ: "không rõ cần bài giảng, bài tập hay post chia sẻ"). Ngược lại để chuỗi rỗng.
- `logistics_topic`: chỉ khi `logistics` — ví dụ "deadline nộp spec", "giờ CP3". Ngược lại chuỗi rỗng.

## Định dạng trả về

Chỉ trả về JSON, không kèm chữ nào khác:

```json
{
  "intent": "find_resource | summarize_thread | logistics | unclear | out_of_scope",
  "search_query": "…",
  "missing_info": "…",
  "logistics_topic": ""
}
```
