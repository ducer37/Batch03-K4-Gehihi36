# Evidence Mining Log — Discord Knowledge Finder
**Owner:** Lê Trọng Việt Dũng  
**Phối hợp:** Cả nhóm thu thập  
**Lần phân tích:** 2026-07-31 12:02:56  
**Nguồn dữ liệu:** `codebase/data/discord_snapshot_sample.json`

---

## Mục Đích

Tài liệu này ghi lại **phương pháp đếm câu hỏi lặp** và **ví dụ nguyên văn** từ Discord của lớp, phục vụ cho:
1. Chuẩn B evidence trong `spec.md` §1 (số đếm + phương pháp kiểm lại được)
2. Bổ sung context về pain point thật sự của học viên

---

## §1. Định Nghĩa "Câu Hỏi Lặp"

**Câu hỏi lặp** là câu hỏi được hỏi **≥2 lần bởi ≥2 người khác nhau** về **cùng chủ đề** trong cùng khóa học, trong đó câu trả lời (hoặc nguồn chứa câu trả lời) **đã tồn tại dưới dạng post/thread trước đó** trên Discord.

**Tiêu chí kỹ thuật:** Jaccard Similarity giữa 2 câu hỏi ≥ 0.35 (sau khi tokenize và bỏ stopwords tiếng Việt).

---

## §2. Phương Pháp Đếm

### Bước 1 — Nguồn dữ liệu
Dữ liệu Discord export từ channel `#chia-se`, `#hoi-dap` bằng DiscordChatExporter, chuyển đổi qua `crawl_discord.py` → `discord_snapshot_sample.json`.

### Bước 2 — Nhận diện câu hỏi
Message được xếp là "câu hỏi" nếu chứa ít nhất một trong các từ/ký hiệu: `?`, `không`, `nào`, `đâu`, `sao`, `thế nào`, `làm thế`, `bao giờ`...

### Bước 3 — Phân nhóm chủ đề
5 nhóm: Deadline/Lịch học, Link/Tài nguyên, Kỹ thuật/Tool/API, Nội dung bài học, Rubric/Đánh giá.

### Bước 4 — Phát hiện câu hỏi lặp
Với mỗi câu hỏi mới, tính Jaccard Similarity với tất cả câu hỏi trước trong cùng nhóm. Nếu ≥ 0.35 → đánh dấu là "lặp".

### Bước 5 — Kiểm chứng
Người khác kiểm lại bằng cách: đọc các ví dụ nguyên văn trong §4 và xác nhận chúng thực sự cùng chủ đề.

---

## §3. Kết Quả Đếm

| Nhóm chủ đề | Tổng câu hỏi | Câu hỏi lặp | Tỉ lệ | Ghi chú |
|---|---:|---:|---:|---|
| Deadline / Lịch học | 5 | 0 | 0.0% | |
| Link / Tài nguyên | 1 | 0 | 0.0% | |
| Kỹ thuật / Tool / API | 1 | 0 | 0.0% | |
| Nội dung bài học | 2 | 0 | 0.0% | |
| Rubric / Đánh giá | 5 | 0 | 0.0% | |
| **Tổng** | **14** | **0** | **0.0%** | |

**Tổng messages/comments quan sát:** 25  
**Phân tích tự động bằng:** `mine_evidence.py` + Jaccard Similarity  
**Ngưỡng "lặp":** Jaccard ≥ 0.35

---

## §4. Ví Dụ Nguyên Văn (≥5)

### Ví dụ 1 — *(Cần bổ sung thủ công từ Discord)*
> **TODO:** Copy câu hỏi nguyên văn tại đây  
> Source: `#channel`, ngày `dd/mm/yyyy`

### Ví dụ 2 — *(Cần bổ sung thủ công từ Discord)*
> **TODO:** Copy câu hỏi nguyên văn tại đây  
> Source: `#channel`, ngày `dd/mm/yyyy`

### Ví dụ 3 — *(Cần bổ sung thủ công từ Discord)*
> **TODO:** Copy câu hỏi nguyên văn tại đây  
> Source: `#channel`, ngày `dd/mm/yyyy`

### Ví dụ 4 — *(Cần bổ sung thủ công từ Discord)*
> **TODO:** Copy câu hỏi nguyên văn tại đây  
> Source: `#channel`, ngày `dd/mm/yyyy`

### Ví dụ 5 — *(Cần bổ sung thủ công từ Discord)*
> **TODO:** Copy câu hỏi nguyên văn tại đây  
> Source: `#channel`, ngày `dd/mm/yyyy`


---

## §5. Kết Luận Đưa Vào spec.md §1

```
Mining Discord (Chuẩn B):
- Khoảng thời gian: Toàn bộ history trong snapshot
- Tổng messages quan sát: 25
- Tổng câu hỏi xác định: 14
- Câu hỏi lặp (đã có nguồn nhưng vẫn hỏi lại): 0 (0.0%)
- Phương pháp: Jaccard Similarity ≥ 0.35 sau tokenize, phân nhóm theo 5 chủ đề
- Script: codebase/src/mine_evidence.py (có thể chạy lại để kiểm chứng)
- Ví dụ nguyên văn: evidence/mining_log.md §4
```

---

## §6. Changelog

| Ngày | Cập nhật | Người |
|---|---|---|
| 2026-07-31 | Phân tích tự động bằng mine_evidence.py | Lê Trọng Việt Dũng |