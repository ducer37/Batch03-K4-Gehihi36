# Evaluation

Thư mục này chứa golden set, rubric chấm và kết quả chạy prototype.

## Việc Cần Có

1. `golden_set.csv`: >=20 case.
2. `rubric.md`: định nghĩa pass/fail cho từng metric.
3. `run_01_results.csv`: kết quả chạy đầy đủ lần 1.
4. `analysis.md`: tổng hợp % và failure lớn nhất.
5. `baseline_benchmark.md` (nếu kịp): so sánh thời gian với Discord Search.

## Quality Bar Dự Kiến

- Task completion rate >=80%.
- Retrieval Hit@3 >=80%.
- Citation precision >=90%.
- Answer/Clarify/Abstain accuracy >=80%.
- Điều kiện cứng: không answer deadline/logistics nếu citation không phải `Thông báo`/official.
- Điều kiện cứng CP4: nếu sync/update thất bại và indexed corpus không đủ căn cứ, hệ thống phải `ABSTAIN` hoặc yêu cầu sync/update, không đoán thông báo mới.

## CP4 - Fresh-Index / Sync Eval

CP4 bổ sung nhóm test cho Fresh-Index RAG:

1. Thông báo mới chưa có trong index, sau khi sync thì retrieve/answer được.
2. Câu hỏi có tín hiệu freshness như "hôm nay", "tối nay", "mới nhất", "link mới".
3. Channel/scope ngoài whitelist.
4. Discord API/tool fail hoặc thiếu permission.
5. Sharing thread mới: sync vào index rồi retrieve từ RAG, không trả lời trực tiếp từ raw connector output.
6. Sharing discovery: câu hỏi mơ hồ/khác keyword tiêu đề nhưng RAG vẫn tìm đúng thread hữu ích.
7. Scope routing: user chọn course/category/room/channel đúng thì thu hẹp nguồn; chọn thiếu hoặc mâu thuẫn thì `CLARIFY`.

File kế hoạch: `eval/cp4_plan.md`.
