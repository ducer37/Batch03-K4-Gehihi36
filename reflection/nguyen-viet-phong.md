# Reflection - Nguyễn Việt Phong

Mã HV: 2A202601975

## Vai trò

Prompt, Guardrail, Risk Scenarios.

## Phần mình làm

Mình đảm nhận phần guardrail design và risk scenario analysis cho `spec.md §5-§6`. Cụ thể mình xác định 4 lớp chỗ khó (Nguồn sự thật / Mơ hồ / Ngoài phạm vi / Đặc thù domain) và viết ≥10 kịch bản với hành vi mong muốn tương ứng. Về kỹ thuật, mình contributed vào `core/policy.py` phần detect ambiguous query và out-of-scope terms, đặc biệt là `PROMPT_INJECTION_TERMS` và `OUT_OF_SCOPE_TERMS` set. Mình cũng viết các test cases ambiguous và disallowed trong `tests/test_engine_policy.py` và `eval/cp3_test_cases.csv` (CP3-015 đến CP3-020). Ngoài ra mình coordinate validation session với 5+ user và tổng hợp feedback vào `validation/`.

## AI đã hỗ trợ mình thế nào

Mình dùng AI để review risk scenarios — đưa kịch bản và hỏi "nếu user nói thế này, hành vi nào là đúng theo nguyên tắc HAX G10?" AI giúp mình refine từng kịch bản, chỉ ra những edge case mình chưa nghĩ tới (ví dụ: community source mâu thuẫn official source — cần tách biệt, không merge). AI cũng support mình viết clarify response template ngắn gọn và rõ ý.

## Một case fail của nhóm và mình học được gì

Case CP3-016 "CP3 thế nào?" — engine ban đầu classify sang `sharing_discovery` thay vì `ambiguous` vì "CP3" không nằm trong `AMBIGUOUS_PATTERNS`. Sau đó mình thêm pattern `^cp\d+\s*(thế nào|sao|là gì)?$` vào `AMBIGUOUS_PATTERNS`. Bài học: regex pattern cần test thật với câu user thực tế viết trong Discord (ít dùng dấu hỏi, hay viết tắt). Mình đã thêm nhiều variant hơn sau khi review chatlog thật.

## Nếu làm tiếp, mình sẽ sửa gì trước

Tăng coverage của `OFFICIAL_ANNOUNCEMENT_TERMS` bằng cách mining thêm từ chatlog Discord thật — hiện tại term set còn hạn chế và bỏ sót một số cách diễn đạt tự nhiên của học viên. Ngoài ra sẽ thêm confidence score vào response để user biết hệ thống "chắc" đến đâu.
