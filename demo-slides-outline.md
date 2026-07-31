# Demo Slides Outline - 6 Trang

## Slide 1 - User & Job

Cần có:

- Actor: học viên cần tìm thread Chia sẻ liên quan, hoặc link/deadline trong Thông báo.
- Core JTBD: tìm lại đúng thread/link/deadline khi chỉ nhớ mang máng nội dung.
- Evidence: n=54; 49/54 gặp khó khi tìm lại thông báo/link quan trọng, 46/54 thấy tốn thời gian khi scroll/Search vẫn không tìm thấy thứ cần.

Thông điệp: Pain không phải "Discord khó dùng", mà là khoảng cách giữa câu hỏi tự nhiên của học viên và cấu trúc thread/thông báo thật trên Discord.

## Slide 2 - Vì Sao Chọn Tính Năng Này

Cần có:

- Bảng impact 3 ứng viên rút gọn.
- Lý do loại daily digest và VLearn follow-up.
- Lý do chọn Knowledge Finder.

Thông điệp: Nhỏ hơn assistant tổng quát, nhưng đo được và giảm lặp câu hỏi.

## Slide 3 - Giải Pháp & Demo Live

Cần có:

- Lát cắt một câu.
- Automation: Conditional.
- Kiến trúc Fresh-Index RAG: sync/update dữ liệu allowlist thường xuyên, sau đó hỏi đáp bằng RAG + citation verification.
- Điều hướng: Auto routing mặc định, user có thể chọn `Thông báo`, `Chia sẻ` hoặc channel đã allowlist.
- Demo 1 happy path.
- Demo 1 hard path.

Case gợi ý:

- Happy: "Deadline nộp AI Spec là khi nào?"
- Happy thread/RAG discovery: "Mình muốn làm prompt đỡ trả lời bừa thì đọc bài nào?" -> đề xuất thread guardrail dù query không trùng tiêu đề.
- Happy official freshness: "Workshop hôm nay có link Zoom chưa?" -> bấm `Sync now` hoặc dùng dữ liệu vừa sync, rồi answer với citation official.
- Hard: "Cái bài agent hôm trước đâu?" -> clarify.

## Slide 4 - Kết Quả Đo

Cần có:

- Quality bar đã chốt.
- Kết quả Run 01.
- 1 failure lớn nhất và nguyên nhân.

Thông điệp: Nếu chưa đạt, nói thật và phân tích failure.

## Slide 5 - User Thật Nói Gì

Cần có:

- >=2 quote từ validation.
- 1 thay đổi đã làm từ feedback, hoặc lý do giữ nguyên.

## Slide 6 - Nếu Có Thêm 1 Tuần

Cần có 2-3 ưu tiên:

1. Hoàn thiện scheduled sync + manual sync button cho `thong-bao-chung`, `Lec-D302`, `Lab-D305` và `chia-se`.
2. Thêm API `/api/chat`, `/api/retrieve`, `/api/sync/*` để UI/Discord bot gọi.
3. Hoàn thiện scope registry cho K3/K4, category, channel, phòng học.
4. Cải thiện reranking, citation-level highlighting và sync freshness evaluation.

Bài học lớn: AI assistant nội bộ đáng tin hơn khi biết đúng lúc không trả lời.
