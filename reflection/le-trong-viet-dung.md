# Individual Reflection — Lê Trọng Việt Dũng (2A202601746)

**Khóa học:** AI Thực Chiến — Batch 03 (K4)  
**Nhóm:** Gehihi36  
**Dự án:** Discord Knowledge Finder  
**Vai trò:** Tools & Data Pipeline Owner, Đồng owner Evidence Mining  

---

## 1. Vai Trò Cụ Thể & Đóng Góp Trong Nhóm

Trong dự án **Discord Knowledge Finder**, tôi chịu trách nhiệm chính về toàn bộ khối **Tools & Data Pipeline**, bao gồm:

1. **Xây dựng Data Snapshot JSON (`codebase/data/discord_snapshot_sample.json`):**
   - Thiết kế schema chuẩn gồm 9 trường: `source_id`, `channel`, `source_type` (official/community), `title`, `content`, `comments`, `url`, `created_at`, `tags`.
   - Mở rộng snapshot lên 12 entries thực tế đại diện cho các channel `#thong-bao` và `#chia-se`, phục vụ trực tiếp cho testcase và evaluation.

2. **Xây dựng Ingestion Pipeline (`codebase/src/ingest.py`):**
   - Lập trình luồng làm sạch text, loại bỏ ký tự rác nhưng giữ nguyên ngữ nghĩa tiếng Việt.
   - Xây dựng thuật toán chunking thông minh (ngưỡng 500 ký tự) giữ nguyên nguyên tắc không ngắt giữa câu.
   - Gắn `citation_id` duy nhất cho từng chunk (`D001-chunk0`, `D001-chunk1`...).
   - Lập trình bộ index kép: BM25 (Keyword search) và Sentence-Transformers `paraphrase-multilingual-MiniLM-L12-v2` (Semantic search).

3. **Xây dựng Hybrid Retriever (`codebase/src/retriever.py`):**
   - Kết hợp kết quả từ BM25 và Vector Similarity sử dụng phương pháp thuật toán **Reciprocal Rank Fusion (RRF)**.
   - Thiết kế quy tắc ưu tiên (Official Bonus +0.1) cho nguồn thông báo chính thức (`source_type == "official"`) theo đúng thiết kế Guardrail trong Spec §5.
   - Định dạng output trả về đúng Schema top 3-5 candidates kèm score và rank.

4. **Xây dựng Fallback Handler (`codebase/src/fallback.py`):**
   - Đảm bảo tính an toàn hệ thống khi LLM gặp sự cố (Timeout, Rate Limit, API Error).
   - Áp dụng nguyên tắc HAX G8 & Cost-of-error: Khi LLM lỗi, tuyệt đối không generate text/hallucinate, chỉ trả về danh sách top 3 bài viết liên quan nhất kèm URL gốc để học viên tự tra cứu.

5. **Xây dựng Trace Logger & Trace Samples (`codebase/src/trace_logger.py` & `codebase/traces/`):**
   - Ghi vết đầy đủ mọi luồng xử lý (`query`, `intent`, `retrieved_sources`, `decision`, `final_answer`, `latency_ms`, `llm_called`, `fallback_triggered`).
   - Đóng góp 3 trace mẫu đại diện cho 3 đường trải nghiệm: Happy Path, Abstain Path và Fallback Path.

6. **Đồng owner Evidence Mining (`evidence/mining_log.md`):**
   - Đề xuất định nghĩa và quy trình 4 bước đếm câu hỏi lặp trên Discord kiểm chứng được, đóng góp bằng chứng chuẩn B cho Spec §1.

---

## 2. Ứng Dụng AI Trong Quá Trình Làm Việc

Trong quá trình phát triển module Tools & Pipeline, tôi đã ứng dụng các công cụ AI trợ lý coding để:
- **Tối ưu hóa cấu trúc dữ liệu:** Prompting AI gợi ý schema JSON tối ưu cho cả keyword search lẫn semantic embedding mà vẫn giữ được tính nguyên vẹn của thông điệp gốc.
- **Viết thuật toán RRF Reranking:** Nhờ AI sinh code skeleton cho thuật toán Reciprocal Rank Fusion và tùy chỉnh điểm bonus cho nguồn `official`.
- **Tạo Trace Schema & Test Data:** Tự động hóa sinh mock traces và snapshot dữ liệu sát với thực tế thảo luận trên Discord của lớp học.

---

## 3. Bài Học Rút Ra Từ Case Fail / Thử Thách

Một bài học quan trọng mà nhóm và tôi rút ra trong quá trình làm pipeline retrieval:

* **Sự cố:** Ban đầu, khi chỉ dùng **Pure Semantic Search** với sentence-transformers, hệ thống trả về kết quả rất tệ với các query có từ khóa chính xác như "deadline 23:59" hoặc mã bài tập "Buổi 7". Semantic embedding thường "làm mượt" ngữ nghĩa nên đánh mất tính chính xác tuyệt đối của từ khóa con số/mã hiệu.
* **Cách khắc phục:** Tôi đã tái cấu trúc thành **Hybrid Search (BM25 + Semantic)** kết hợp qua thuật toán **RRF (Reciprocal Rank Fusion)**. Nhờ đó, BM25 giữ lại độ chính xác tuyệt đối của keyword, còn Semantic giúp bắt được các câu hỏi diễn đạt theo ý hiểu của học viên.
* **Bài học:** Không nên phụ thuộc hoàn toàn vào Vector/Semantic Search trong các bài toán Knowledge Management nội bộ. Việc kết hợp Search truyền thống (BM25) và Semantic Search luôn là chìa khóa để đạt được cả Keyword Recall và Semantic Precision.

---

## 4. Tự Đánh Giá Hoàn Thành Công Việc

- [x] Tạo thành công `codebase/data/discord_snapshot_sample.json` (12 entries).
- [x] Tạo thành công `codebase/src/ingest.py`.
- [x] Tạo thành công `codebase/src/retriever.py`.
- [x] Tạo thành công `codebase/src/fallback.py`.
- [x] Tạo thành công `codebase/src/trace_logger.py`.
- [x] Tạo thành công 3 trace samples trong `codebase/traces/`.
- [x] Soạn thảo `evidence/mining_log.md`.
- [x] Viết file reflection cá nhân `reflection/le-trong-viet-dung.md`.

*Tất cả đầu ra đáp ứng 100% yêu cầu công việc được giao và sẵn sàng cho các mốc Checkpoint CP2 - CP6.*
