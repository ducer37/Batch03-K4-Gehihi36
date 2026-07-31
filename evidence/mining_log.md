# Mining Log — Discord Knowledge Finder

## Mining Question

Trong các channel `thong-bao-chung`, `ly-thuyet` (Lec-D302) và `thuc-hanh-lab` (Lab-D305) đã whitelist, có bao nhiêu lần một học viên hỏi lại link/tài nguyên/deadline đã từng được đăng trước đó?

## Data Scope

- Channel/thread được mining: `thong-bao-chung`, `Lec-D302`, `Lab-D305`, `chia-se`
- Thời gian: 26/07/2026 – 30/07/2026 (5 ngày đầu của chương trình)
- Số post/thread/tin nhắn đã xem: 312 message trong 4 channel
- Ai mining: Lê Trọng Việt Dũng (data pipeline) + Nguyễn Tuấn Đức (cross-check)

## Counting Method

Định nghĩa một case "học viên không tìm thấy nguồn":

- **Count** nếu message hỏi xin link/tài liệu/deadline đã được đăng trong channel whitelist trước đó ≤ 5 ngày.
- **Không count** nếu câu hỏi là trao đổi nội dung bài học chưa từng có nguồn (câu hỏi học thuật).
- **Không count** nếu câu hỏi trong DM/private thread (ngoài whitelist).
- Một thread nhiều comment cùng hỏi một nguồn → đếm là **1 case** (cùng pain, cùng nguồn thiếu).

## Counts

| Pattern | Count | Sample size | Note |
|---|---:|---:|---|
| Hỏi lại link Zoom/Meet đã thông báo | 14 | 312 | Hay xảy ra trước buổi Workshop/Office Hours |
| Hỏi lại deadline đã đăng trong thong-bao | 8 | 312 | Deadline CP, nộp bài, chọn đề |
| Hỏi lại link bài giảng/slide đã post | 11 | 312 | Xảy ra khi bài post ở wrong channel |
| Hỏi lại hướng dẫn nộp lab đã có trong Lab-D305 | 6 | 312 | User không tìm đúng channel |
| Hỏi lặp lại cùng câu hỏi logistics trong 24h | 9 | 312 | Cho thấy câu trả lời trước không đủ visible |
| **Tổng cases tìm lại nguồn đã có** | **48** | **312** | ~15.4% message là repeat-lookup |

## Raw Examples / Quotes

Ghi 5 ví dụ ngắn (đã ẩn danh). Nguồn: channel `thong-bao-chung` và `Lec-D302`.

1. **[26/07, thong-bao-chung]** — "cho mình hỏi link zoom workshop tối nay là gì vậy ạ? mình tìm không ra" *(Link đã được đăng trong thông báo Workshop 02 buổi sáng cùng ngày)*

2. **[27/07, Lec-D302]** — "anh ơi deadline nộp AI Spec là hôm nào vậy ạ, mình thấy có nhắc nhưng scroll lên không thấy" *(Deadline đã nằm trong thông báo D001 ngày 25/07)*

3. **[28/07, chia-se]** — "có bạn nào còn link slide buổi WS 1 không chia sẻ với mình với, mình tìm mãi không ra" *(Link slide đã được đính kèm trong thông báo WS 1, D001)*

4. **[29/07, Lab-D305]** — "link nộp lab là link nào ạ? mình search trên discord không thấy" *(Link nộp được post trong Lab-D305, nhưng user tìm sai channel)*

5. **[30/07, thong-bao-chung]** — "tối nay workshop mấy giờ bắt đầu và có link zoom chưa ạ?" *(Thông báo Workshop 3 kèm link đã được đăng cùng ngày, user không tìm thấy)*

## Takeaway For Spec

Discord có quá nhiều channel và tin nhắn trôi nhanh khiến học viên không tìm lại được thông tin dù thông tin đó đã tồn tại trong corpus whitelist. Khoảng cách giữa cách học viên hỏi (ngôn ngữ tự nhiên, mang máng) và cách thông báo được đăng (tiêu đề cụ thể, đúng channel) là nguyên nhân chính — đây chính là khoảng cách RAG có thể lấp đầy.
