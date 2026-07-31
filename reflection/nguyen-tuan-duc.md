# Reflection - Nguyễn Tuấn Đức

Mã HV: 2A202601380

## Vai trò

Nhóm trưởng, Product Architect, AI Engine.

## Phần mình làm

Mình đảm nhận thiết kế toàn bộ kiến trúc hệ thống từ spec đến implementation: viết `spec.md` bao gồm lát cắt, non-goals, automation decision và 4 lớp chỗ khó. Về kỹ thuật, mình build `engine.py` (orchestrator chính), `core/policy.py` (classify intent và routing), `core/sufficiency.py` (sufficiency gate), `generation/response_builder.py` (template responses), và `core/citation_verifier.py`. Mình cũng viết toàn bộ unit test trong `tests/` và đảm bảo 12/12 test cases pass sau mỗi lần sửa. Ngoài ra mình làm API layer (`src/api.py`) cho endpoint `/api/chat` và `/api/retrieve`.

## AI đã hỗ trợ mình thế nào

AI (Claude) hỗ trợ mình rất nhiều trong việc debug routing logic — cụ thể là lúc `has_direct_overlap` trả về False cho query tiếng Việt có toàn stopwords, khiến pipeline ABSTAIN thay vì hỏi lại. AI phân tích root cause chính xác và gợi ý thêm `clarify_question` vào `SufficiencyResult` để engine có thể route sang CLARIFY thay vì im lặng ABSTAIN. Mình dùng AI để pair-review code trước khi commit, kiểm tra edge cases trong policy routing và viết test cases cho từng scenario khó.

## Một case fail của nhóm và mình học được gì

Run 01 trên bộ CP3 đạt 13/20 (65%) — thấp hơn quality bar 80%. Hầu hết lỗi do routing nhầm: câu hỏi "Workshop 1 diễn ra lúc mấy giờ?" bị classify sai vì keyword "mấy giờ" không map vào `OFFICIAL_ANNOUNCEMENT_TERMS`. Bài học: không nên assume từ khóa tiếng Việt tự nhiên sẽ match literal term set — cần test với câu thật từ Discord thay vì câu viết theo format clean. Sau khi thêm "mấy giờ" và các event identifier (Workshop 1/2/3, Office Hours 01/02) vào routing terms, run 03 đạt 20/20.

## Nếu làm tiếp, mình sẽ sửa gì trước

Thêm multi-turn conversation để hệ thống có thể follow up khi user cung cấp thêm context sau CLARIFY. Hiện tại mỗi turn là stateless. Ngoài ra sẽ build user profile store để tự detect course/class của user từ lần đầu hỏi, tránh phải hỏi lại mỗi lần query về official source.
