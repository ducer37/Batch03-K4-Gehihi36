# Reflection - Ngô Quang Anh

Mã HV: 2A202601106

## Vai trò

Testcase Design, Evaluation, Fresh-Index Eval.

## Phần mình làm

Mình đảm nhận toàn bộ eval framework: thiết kế `eval/golden_set.csv` (24 cases phủ đủ 4 lớp chỗ khó theo taxonomy), viết `src/eval_runner.py` để chạy golden set tự động và xuất kết quả CSV, định nghĩa chiều chất lượng và quality bar trong `spec.md §7`. Mình cũng chạy các lượt eval CP3 (cp3_run_01 đến cp3_run_03) và phân tích nguyên nhân fail ở từng case để nhóm fix. Ngoài ra mình viết `eval/rubric.md` hướng dẫn cách chấm từng chiều chất lượng để người ngoài nhóm vẫn cho ra kết quả giống nhau.

## AI đã hỗ trợ mình thế nào

AI hỗ trợ mình thiết kế golden set đa dạng — mình đưa 5 case đầu và hỏi "còn thiếu những loại scenario nào để phủ đủ 4 lớp chỗ khó?". AI liệt kê các gap: chưa có case community-official conflict, chưa có case timeout/fallback, chưa có rare case về scope ngoài allowlist. Mình bổ sung thêm G024 (authority routing khi mix) và một số case từ gợi ý đó. AI cũng giúp mình viết `eval_runner.py` phần compare expected vs actual decision.

## Một case fail của nhóm và mình học được gì

CP3-013 ("Lịch thi cuối khóa ngày nào?") — ở run 01, engine trả `answer` thay vì `abstain`. Nguồn D004 về chọn đề tài được retrieve do có overlap keyword "khóa", nhưng không trả lời câu hỏi. Engine vẫn pass sufficiency gate vì overlap đủ. Bài học: sufficiency gate cần check relevance chặt hơn, không chỉ keyword overlap — cần xem retrieved chunk có thực sự trả lời được question type không. Sau khi fix `has_direct_overlap` với cải thiện logic, case này pass abstain đúng.

## Nếu làm tiếp, mình sẽ sửa gì trước

Tăng golden set lên 50+ case, đặc biệt là các case fresh-index (câu hỏi về thông báo mới nhất — test xem sync có đưa data vào index đúng không trước khi trả lời). Hiện tại golden set chưa có case nào kiểm tra freshness end-to-end từ Discord sync đến answer.
