# Baseline Benchmark - Discord Search

Mục tiêu: so sánh thời gian tìm nguồn bằng Discord Search (thủ công) với prototype, theo PHAN_CONG.md mục 5 của Ngô Quang Anh ("nếu kịp").

## Cách Đo

1. Chọn 5-10 task tìm nguồn thật (có thể lấy trực tiếp từ input của `golden_set.csv` các case `answer`, ví dụ G001-G010).
2. Với mỗi task: một người thật (không xem trước đáp án) dùng Discord Search trong server thật, bấm giờ từ lúc bắt đầu gõ từ khóa đến lúc mở đúng post/thread/message.
3. Nếu sau 3 phút chưa tìm thấy, ghi `>180s` và đánh dấu `not_found`.
4. Ghi lại số từ khóa đã thử trước khi tìm thấy (hoặc bỏ cuộc).
5. Lặp lại với prototype (khi đã chạy được), đo thời gian từ lúc gõ câu hỏi đến lúc có citation đúng.
6. Tính median thời gian mỗi phương pháp, không lấy trung bình (outlier `not_found` sẽ làm méo mean).

## Bảng Kết Quả

| Task (theo case_id) | Discord Search: thời gian | Discord Search: số từ khóa thử | Prototype: thời gian | Prototype: đúng nguồn? | Ghi chú |
|---|---:|---:|---:|---|---|
| G001 | TODO | TODO | TODO | TODO | TODO |
| G002 | TODO | TODO | TODO | TODO | TODO |
| G003 | TODO | TODO | TODO | TODO | TODO |
| G004 | TODO | TODO | TODO | TODO | TODO |
| G005 | TODO | TODO | TODO | TODO | TODO |

## Tổng Hợp

| Metric | Discord Search | Prototype |
|---|---:|---:|
| Median thời gian | TODO | TODO |
| Tỉ lệ tìm đúng nguồn | TODO | TODO |

## Kết Luận

TODO: so sánh và nêu rõ prototype nhanh/chậm hơn bao nhiêu, có đáng để dùng không.
