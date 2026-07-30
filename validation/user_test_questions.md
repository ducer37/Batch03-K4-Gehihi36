# Kịch bản hỏi user khi test — phần guardrail

Owner: Nguyễn Việt Phong (2A202601975). Dùng chung với `validation/user_test_log.csv` (log do cả nhóm ghi).

Mục tiêu riêng của phần này: đo xem **cách hệ thống từ chối / hỏi lại có làm user tin hơn hay bực hơn**, vì đó là chỗ guardrail quyết định trải nghiệm.

## Cách chạy một phiên (10 phút)

1. Không giải thích trước hệ thống làm được gì — để user tự đọc màn hình đầu.
2. Giao task thật, không đọc sẵn câu hỏi mẫu cho user gõ theo.
3. Bắt buộc cho user gặp **cả 3 loại phản hồi**: một câu được trả lời, một câu bị hỏi lại, một câu bị từ chối.
4. Ghi quote nguyên văn, không diễn giải lại.

## 3 câu hỏi bắt buộc hỏi user (sau khi test)

| # | Câu hỏi | Đo cái gì | Ghi vào đâu |
|---|---|---|---|
| 1 | "Lúc hệ thống **hỏi lại** thay vì trả lời luôn, bạn thấy nó cẩn thận hay thấy phiền? Vì sao?" | GR-09 có đang thu hẹp đúng chỗ mơ hồ không, hay chỉ làm user mất thêm một lượt | `observations` + `verbatim_quote` |
| 2 | "Lúc hệ thống **nói không biết** và chỉ hiện mấy post gần nhất, bạn tin nó hơn hay nghi ngờ nó hơn?" | GR-01/GR-04/GR-08: từ chối có làm tăng niềm tin không, hay user thấy công cụ vô dụng | `verbatim_quote` + `severity` |
| 3 | "Bạn có bấm vào link nguồn để kiểm lại không? Nếu không thì vì sao — vì tin, hay vì ngại?" | Citation có thật sự được dùng để kiểm chứng không, hay chỉ là đồ trang trí | `needed_to_ask_chat` + `observations` |

## Câu hỏi phụ (hỏi nếu còn thời gian)

- "Câu trả lời này là quy định của khoá hay là kinh nghiệm của một bạn học viên?" → kiểm GR-06: nhãn nguồn cộng đồng có đọc được không.
- "Nếu câu trả lời sai deadline, bạn sẽ trách công cụ hay tự trách mình đã không kiểm lại?" → kiểm mức automation Conditional có đúng kỳ vọng người dùng không.

## Tín hiệu cần ghi lại

| Tín hiệu | Nghĩa là gì | Việc phải làm sau đó |
|---|---|---|
| User đọc câu clarify rồi **gõ lại từ đầu** thay vì trả lời câu hỏi | Câu hỏi lại chưa nêu lựa chọn đủ cụ thể | sửa prompt 02 (mục clarify_options) |
| User nói "vậy thôi mình tự tìm" sau khi bị abstain | Từ chối đang bị hiểu là bỏ mặc | sửa thông điệp abstain (GR-11), luôn kèm nguồn gần nhất |
| User tin ngay câu trả lời logistics mà không bấm nguồn | Rủi ro đúng lớp ④ | giữ nguyên GR-03, cân nhắc hiển thị nổi bật hơn nhãn CHÍNH THỨC |
