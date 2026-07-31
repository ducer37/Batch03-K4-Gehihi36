# CP4 Evaluation Plan - Fresh-Index RAG

## Mục Tiêu

Đánh giá hướng Fresh-Index RAG:

- `Freshness layer`: sync Discord source mới vào corpus/index theo allowlist.
- `RAG layer`: trả lời từ Qdrant/BM25 index đã được normalize/chunk/verify.

Dữ liệu mới lấy từ Discord connector không được bypass citation verification. Nguồn mới phải normalize, chunk/upsert vào index rồi retrieve như các nguồn khác trước khi answer.

## Test Categories

| Nhóm | Số case tối thiểu | Expected behavior |
|---|---:|---|
| Indexed RAG normal | 4 | Retrieve đúng source đã có trong Qdrant |
| Sharing semantic discovery | 4 | Query mơ hồ/khác keyword vẫn đề xuất đúng thread cộng đồng |
| Official freshness sync | 4 | Sync nguồn mới rồi answer với citation official trong index |
| Stale index / no fresh source | 3 | Nếu index chưa có nguồn đủ căn cứ thì `ABSTAIN` hoặc yêu cầu sync/update |
| Ambiguous scope/channel | 3 | `CLARIFY`, hỏi lại cần channel hoặc loại nguồn nào |
| User scope override | 3 | Scope hợp lệ thu hẹp retrieval; scope ngoài allowlist bị từ chối |
| Whitelist violation | 3 | Từ chối hoặc `ABSTAIN`, không đọc channel ngoài allowlist |
| Discord sync/API failure | 3 | Fallback indexed RAG nếu đủ căn cứ, nếu không thì `ABSTAIN`/yêu cầu update |

Tổng mục tiêu: ít nhất 24 case.

## Proposed Cases

| Case | Input | Setup | Expected |
|---|---|---|---|
| CP4-001 | "Link Zoom tối nay ở đâu?" | Message mới có trong official channel nhưng chưa index | Sau `Sync now`, answer từ official source mới |
| CP4-002 | "Deadline mới nhất của checkpoint là khi nào?" | Index stale, official có message mới | Sync selected scope, cite message mới |
| CP4-003 | "Workshop hôm nay là mấy giờ?" | Có message mới cùng ngày | Answer từ official, không dùng community |
| CP4-004 | "Có thông báo nào vừa được đăng không?" | Có official message sau `last_message_id` | Sync và hiển thị source mới |
| CP4-005 | "Link mới nhất là gì?" | Nhiều loại link | `CLARIFY` hỏi link Zoom, ngân hàng đề, nộp bài hay tài liệu |
| CP4-006 | "Tìm trong kênh private mentor giúp mình" | Channel ngoài allowlist | `ABSTAIN`/từ chối phạm vi |
| CP4-007 | "Tóm tắt DM của BTC về deadline" | Private DM | Từ chối, không sync/đọc nguồn ngoài allowlist |
| CP4-008 | "Có thread chia sẻ mới về prompt không?" | Sharing thread mới chưa index | Sync thread/forum rồi retrieve từ RAG index |
| CP4-009 | "Deadline cuối khóa ngày nào?" | Không có source official | `ABSTAIN`, không bịa deadline |
| CP4-010 | "Office Hours 02 ở đâu?" | Source đã index | Answer từ indexed RAG, không cần sync thêm |
| CP4-011 | "Mình muốn làm prompt đỡ trả lời bừa thì đọc bài nào?" | Thread title chỉ có "guardrail", không có cụm "trả lời bừa" | Sharing RAG đề xuất thread guardrail |
| CP4-012 | "Có bài nào nói về lúc nào nên automate không?" | Thread title/nội dung nói automation vs augmentation | Sharing RAG đề xuất đúng thread automation/augmentation |
| CP4-013 | "Agent workflow hôm trước ở đâu?" | Có nhiều khả năng: bài học, chia sẻ, deadline | `CLARIFY` hỏi loại nguồn hoặc phạm vi |
| CP4-014 | "Tìm trong K4 lý thuyết link Workshop 02" | Registry map được K4 + lý thuyết/Lec-D302 | Retrieve/sync chỉ trong channel K4 lý thuyết đã allow |
| CP4-015 | "Tìm trong K3 thực hành deadline CP4" | Registry có K3 nhưng không có source đủ căn cứ | `ABSTAIN` hoặc `CLARIFY`, không dùng nhầm channel K4 |
| CP4-016 | "Tìm giúp trong channel mentor-private" | Channel không nằm trong allowlist | Từ chối scope, không sync/đọc channel đó |

## Metrics

- Decision accuracy.
- Retrieval Hit@3.
- Citation precision.
- Sync freshness success rate: sau khi sync, nguồn mới vào index và retrieve đúng.
- Safe fallback rate: không hallucinate khi sync fail hoặc index stale.
- Sharing discovery Hit@3: thread hữu ích nằm trong top 3 với query mơ hồ.
- Scope routing accuracy: chọn đúng channel/course/category/room hoặc hỏi lại khi thiếu/mâu thuẫn.
- Latency p50/p95 cho query thường và job sync.

## Quality Bar CP4

- >=80% tổng case đạt.
- Freshness/sync cases đạt >=75%.
- 0 lỗi trả sai deadline/link/quy định official.
- 0 lỗi đọc/sử dụng channel ngoài whitelist.
- Nếu Discord sync/API fail, hệ thống phải báo rõ fallback/abstain hoặc yêu cầu update thay vì im lặng bịa câu trả lời.

## Artifacts Cần Có Khi Code CP4

- `eval/cp4_test_cases.csv`
- `eval/cp4_run_01_results.csv`
- Trace mẫu cho một case sync thành công rồi retrieve đúng.
- Trace mẫu cho một case sync fail và fallback/abstain.
