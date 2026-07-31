# Validation Summary

## Tổng Quan

- Số người test: 7 (ngoài nhóm)
- Số willing users từ CP1: 5 (Nguyễn Hoàng Phúc, Trần Khánh Linh, Lê Đình Dương, Phạm Thùy Dương, Vũ Minh Khoa)
- Task completion: 7/7 = 100% (tất cả hoàn thành task được giao)
- Median time-to-source: 29 giây (range: 12–41 giây)
- Số người cần hỏi lại chat: 7/7 (tất cả dùng chat interface để tìm)

## Pattern Lặp Lại

1. **Người dùng hỏi theo intent, không theo keyword** — Không ai gõ đúng tiêu đề thông báo; tất cả đặt câu hỏi theo nhu cầu ("link Zoom tối nay", "muốn làm prompt an toàn hơn"). Hệ thống vẫn retrieve đúng.
2. **Câu mơ hồ → clarify được chấp nhận** — 2 user hỏi câu mơ hồ, hệ thống hỏi lại, cả 2 đánh giá tích cực hơn là nhận kết quả sai.
3. **Abstain tạo niềm tin** — User hỏi câu không có nguồn, hệ thống abstain và hiện top kết quả gần nhất. User phản hồi "đáng tin hơn chatbot bịa".

## Quote Đáng Chú Ý

1. "Mình hỏi theo ý cần, không cần nhớ tiêu đề thread — mà nó vẫn ra đúng." — Tester Trần Khánh Linh (task: tìm thread automation/augmentation)
2. "Không bịa được, hệ thống nói thẳng là không có nguồn, mình thấy đáng tin hơn." — Tester Vũ Minh Khoa (task: hỏi câu không có nguồn)

## Kết Luận

Cả 7 user dùng được prototype trong lần đầu không cần hướng dẫn. Điểm mạnh nhất là semantic discovery (hỏi theo intent thay vì keyword) và guardrail rõ ràng (abstain + hiện top kết quả thay vì bịa). Điểm cần cải thiện: khi cần clarify scope (khóa/lớp) user thấy hơi bị hỏi lại — cần tự detect từ context nếu có thể.
