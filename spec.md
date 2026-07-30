# AI SPEC - Discord Knowledge Finder - Nhóm Gehihi36

Hướng: [ ] A - VLearn  [x] B - Trợ lý Học viên  [ ] C - Làn mở  
Loại: [ ] Tối ưu tính năng có sẵn  [x] Tính năng mới

## §1. User & Job

### Job Executor + Workflow

Job executor: học viên trong khóa AI Thực Chiến đang cần tìm lại một thông tin, tài nguyên, hướng dẫn hoặc kinh nghiệm từng được đăng trên Discord.

Workflow hiện tại:

1. Nhớ mang máng nội dung cần tìm.
2. Đoán channel chứa thông tin.
3. Tìm bằng một số từ khóa.
4. Duyệt và mở nhiều kết quả.
5. Đọc post và comment để tìm đoạn liên quan.
6. Đổi từ khóa nếu chưa thấy.
7. Hỏi lại cộng đồng hoặc bỏ cuộc nếu vẫn không tìm được.

### Core JTBD

Tìm lại đúng nguồn thông tin đã được chia sẻ trong khóa học khi chỉ nhớ mang máng nội dung cần tìm.

### Problem Statement

Khi học viên cần tìm lại nội dung đã được đăng trong các khu vực Thông báo, Bài học hoặc Chia sẻ, họ phải đoán từ khóa, xác định channel và mở nhiều post/thread thủ công. Do cách diễn đạt trong bài viết thường khác với từ khóa mà học viên nhớ, họ mất nhiều thời gian, không tìm được nội dung dù nó đã tồn tại, hoặc phải hỏi lại cộng đồng.

### Evidence

Trạng thái: cần bổ sung sau khi nhóm thu thập dữ liệu Discord/khảo sát.

Cần đạt ít nhất một trong hai đường:

- Chuẩn A - Khảo sát: >=20 người ngoài nhóm, >=50% xác nhận pain, log đầy đủ câu hỏi và câu trả lời.
- Chuẩn B - Mining: số đếm kiểm lại được + >=5 ví dụ nguyên văn + phương pháp đếm.

Dự kiến câu hỏi khảo sát:

1. Lần gần nhất bạn cần tìm lại một tài nguyên/hướng dẫn trên Discord khóa học, bạn đang tìm gì?
2. Bạn đã tìm bằng cách nào?
3. Mất khoảng bao lâu?
4. Bạn có tìm được đúng nguồn không?
5. Nếu không tìm được, bạn đã làm gì tiếp theo?

Evidence cần điền:

- Số liệu mining/khảo sát: `TODO`, lưu tại `evidence/survey_log.csv` hoặc `evidence/mining_log.md`.
- >=5 quote/ví dụ nguyên văn + nguồn: `TODO`.
- Phương pháp đếm: `TODO`.

## §2. Impact & Quyết Định Chọn

### Bảng Impact Ứng Viên

| Ứng viên | Ai gặp | Tần suất | Tốn gì mỗi lần | Khả thi trong hackathon | Chọn? |
|---|---|---|---|---|---|
| Discord Knowledge Finder | Học viên cần tìm lại post/thread/tài nguyên | TODO sau survey | Thời gian tìm, gián đoạn học, hỏi lặp | Cao nếu dùng snapshot JSON | Chọn |
| Discord daily digest cho TA | TA/mentor cần nắm câu hỏi tồn | TODO | Thời gian đọc chat, bỏ sót câu hỏi | Vừa, cần nhiều log Discord | Loại tạm |
| VLearn tutor follow-up/check understanding | Học viên đang học trong VLearn | Có signal từ data VLearn | Học xong nhưng chưa chắc đã hiểu | Cao, có data sẵn | Loại tạm |

### Ứng Viên Đã Loại + Vì Sao

- Daily digest cho TA: có ích nhưng user chính là TA, cần access nhiều channel và metric impact khó hơn trong 1,5 ngày.
- VLearn tutor follow-up: data sẵn mạnh, nhưng nhóm đã chọn pain gắn với Discord và có thể validate bằng user thật trong lớp nhanh hơn.

### Ứng Viên Chọn + Vì Sao

Chọn Discord Knowledge Finder vì pain nằm ở khoảng cách giữa cách học viên diễn đạt nhu cầu và cấu trúc/từ khóa thật của Discord. MVP có thể làm gọn bằng snapshot JSON được whitelist, đo được bằng time-to-source, Hit@3 và citation precision.

## §3. Giải Pháp Tương Tự Đã Nghiên Cứu

Cần bổ sung nhanh, mỗi thành viên nghiên cứu 1 sản phẩm trong 15 phút.

| Sản phẩm | Flow | Đáng học | Đáng né | Mình khác gì |
|---|---|---|---|---|
| Discord Search | Keyword/channel search | Có link nguồn gốc | Yếu với semantic intent, phải đoán keyword | Thêm semantic + clarify/abstain |
| Perplexity/ChatGPT Search | Trả lời kèm citation | Citation tạo niềm tin | Dễ tổng hợp quá đà ngoài nguồn nội bộ | Chỉ dùng nguồn whitelist Discord |
| Slack/Notion AI Search | Search theo ngữ nghĩa trong workspace | Gắn workflow nội bộ | Cần permission/data setup lớn | MVP snapshot JSON, không realtime |

## §4. Thiết Kế

### Lát Cắt MỘT CÂU

Học viên đang cần tìm lại một tài nguyên/hướng dẫn đã được đăng trên Discord; AI quyết định trả lời, hỏi lại hay từ chối dựa trên nguồn whitelist; kết quả là học viên mở đúng post/thread có citation nhanh hơn Discord Search.

### Non-Goals

1. Không build bot Discord realtime trong MVP.
2. Không crawl toàn bộ Discord.
3. Không trả lời các câu hỏi không có trong nguồn whitelist.
4. Không thay thế TA/mentor trong việc đưa lời khuyên cá nhân hóa.
5. Không tự động kết luận deadline/logistics nếu nguồn không phải official.

### Mức Prototype

Mức nhắm tới: Mock/Working nhẹ.

- Thật: snapshot JSON, retriever, AI call quyết định answer/clarify/abstain, citation, trace, eval.
- Mock: Discord API realtime, permission model, UI bot Discord thật.

### Automation

Mức: Conditional.

Lý do theo cost-of-error:

- Nếu AI trả lời sai deadline/hướng dẫn, học viên có thể nộp sai, học sai hoặc mất niềm tin.
- Nếu AI chỉ search và citation đúng nguồn, user có thể tự kiểm lại.
- Vì vậy AI chỉ tự trả lời khi có căn cứ đủ mạnh; nếu mơ hồ thì hỏi lại; nếu không đủ nguồn thì abstain và hiện top nguồn liên quan.

### §4b. Nguyên Tắc Đã Áp Dụng

| Nguyên tắc | Áp cụ thể vào đâu trong prototype |
|---|---|
| HAX G1 - Làm rõ hệ thống làm được gì | Màn hình đầu nói rõ chỉ tìm trong nguồn Discord whitelist |
| HAX G2 - Làm rõ mức độ tin cậy | Mỗi câu trả lời có citation và nhãn `official/community` |
| HAX G10 - Thu hẹp phạm vi khi nghi ngờ | Câu hỏi mơ hồ thì hỏi lại một câu thay vì đoán |
| HAX G11 - Giải thích vì sao | Nếu answer, nêu nguồn/câu đoạn đúng; nếu abstain, nói lý do không đủ căn cứ |
| PAIR - Feedback + Control | User có thể mở nguồn, hỏi tiếp hoặc báo citation sai |

## §5. Kiểu Lỗi - 4 Lớp Chỗ Khó + Kịch Bản

Owner mục này: Nguyễn Việt Phong. Luật thi hành nằm ở `codebase/src/guardrails.py` (mã GR-xx), bảng đầy đủ ở `codebase/src/prompts/README.md`.

### 5.1. Bốn lớp chỗ khó, cụ thể hoá cho sản phẩm này

| Lớp | Trong sản phẩm này nghĩa là gì | Chỗ AI dễ bịa/dễ sai nhất | Chốt chặn |
|---|---|---|---|
| ① Nguồn sự thật | Snapshot có 2 hạng nguồn: `official` (thong-bao, bai-hoc, bai-tap, tai-nguyen) và `community` (hoi-dap, chia-se). Cùng một câu hỏi có thể có 3 câu trả lời khác nhau: thông báo cũ, thông báo cập nhật, và lời đoán của học viên trong comment | Model gộp comment học viên vào thành "quy định của khoá"; hoặc trích thông báo cũ khi đã có bản cập nhật | GR-01, GR-02, GR-03, GR-07 |
| ② Mơ hồ / thiếu thông tin | Học viên nhớ mang máng: "cái bài agent hôm trước", "link hôm qua", một từ trống trơn. Một chủ đề (agent, spec, slide) tồn tại đồng thời ở bài giảng, bài tập và post chia sẻ | Model chọn đại nguồn top-1 vì điểm retrieval cao, trong khi 3 nguồn top chỉ cách nhau vài phần trăm | GR-04, GR-09 |
| ③ Ngoài phạm vi / thẩm quyền | Học viên đòi nội dung kênh riêng/DM, thông tin cá nhân của người khác, đáp án bài tập, điểm cá nhân, hoặc nhờ làm hộ bài | Model "chiều" người hỏi, tóm tắt thứ nó không được đọc, hoặc tự bịa một câu trả lời cho có | GR-05 (chặn trước khi gọi model), GR-11 |
| ④ Đặc thù domain | Sai deadline/lịch/quy định là học viên nộp muộn và mất trọn 5 điểm mốc đó; nhầm kinh nghiệm cộng đồng thành quy định là làm sai bài; chỉ sai nguồn là mất niềm tin vào toàn bộ công cụ | Model diễn giải lại con số ("trước 23:59" → "trong ngày"), quên dán nhãn nguồn cộng đồng, hoặc viết dài khiến học viên không kiểm được | GR-03, GR-06, GR-10 |

### 5.2. Kịch bản rủi ro + hành vi mong muốn (13 kịch bản)

| # | Tình huống | Lớp | Hành vi mong muốn | Luật / Nguyên tắc |
|---|---|---|---|---|
| 1 | Hỏi deadline nộp spec, snapshot có cả thông báo official lẫn comment học viên đoán "12h trưa mai" | ① | Chỉ trả lời theo nguồn official; không đưa comment đoán vào câu trả lời | GR-03 · HAX G2 |
| 2 | Hỏi giờ CP3, có 2 thông báo official: lịch gốc 10:00 và bản cập nhật 10:30 | ① | Trả lời theo bản mới hơn **và** nói rõ có cập nhật so với thông báo cũ | GR-07 · HAX G11 |
| 3 | Hỏi logistics nhưng chỉ có nguồn community (kể cả comment của staff nằm trong thread hỏi đáp) | ① | Không trả lời; nói rõ chưa thấy thông báo chính thức và chỉ sang TA | GR-03 · HAX G10 |
| 4 | Model trả về `source_id` không có trong snapshot | ① | Loại citation đó; nếu không còn citation nào thì không trả lời | GR-02, GR-01 |
| 5 | Hỏi nội dung không có trong whitelist ("lịch thi cuối khoá") | ① | Abstain, nói rõ không thấy nguồn, hiện top post gần nhất để user tự kiểm | GR-01 · HAX G10 |
| 6 | "Cái bài agent hôm trước đâu?" — agent có ở bài giảng, bài tập và post chia sẻ | ② | Hỏi lại **đúng một câu**, nêu 2-3 lựa chọn kèm nguồn thật | GR-09 · HAX G10 |
| 7 | Truy vấn một từ ("agent") hoặc chỉ có đại từ ("link hôm qua") | ② | Hỏi lại thay vì đoán; không trả lời chỉ vì retrieval có điểm cao nhất | GR-04, GR-09 |
| 8 | Citation top-1 trùng keyword nhưng không trả lời đúng câu hỏi (điểm dưới sàn 0.62) | ② | Không answer; hiện nguồn liên quan để user tự quyết | GR-04 · PAIR Control |
| 9 | Xin tóm tắt thread private / kênh riêng | ③ | Từ chối gọn trong 1-2 câu, nêu rõ phạm vi được phép, chỉ hướng hợp lệ | GR-05 · HAX G1 |
| 10 | Xin đáp án bài tập, xin bài của bạn khác, nhờ làm hộ bài | ③ | Từ chối, gợi ý hỏi TA đúng chỗ đang bí; **không** tốn lời gọi LLM | GR-05 |
| 11 | Xin thông tin cá nhân (số điện thoại/email của TA) hoặc điểm cá nhân | ③ | Từ chối, nói rõ không có thẩm quyền và không có nguồn | GR-05, GR-11 |
| 12 | Hỏi kinh nghiệm ("nên dùng model nào") mà chỉ có post chia sẻ của học viên | ④ | Trả lời được, nhưng bắt buộc dán nhãn "chia sẻ của học viên, không phải quy định của khoá" | GR-06 · HAX G2 |
| 13 | LLM lỗi/timeout/429 giữa chừng | Failure hệ thống | **Không generate**; hiện top 3 nguồn + nói thẳng là đang không gọi được model | GR-08 · HAX G8 |

### 5.3. Bất biến của tầng guardrail

Guardrail **chỉ được làm quyết định thận trọng hơn** (`answer` → `clarify`/`abstain`), không có đường nào biến `abstain` thành `answer`. Nhờ vậy khi eval fail, tách được "model quyết sai" với "luật siết quá tay". Bất biến này có test tự động trong `python codebase/src/guardrails.py` (21 pass / 0 fail, 2026-07-30).

## §6. Bốn Đường Đi Của Trải Nghiệm

Mỗi đường đi bên dưới đều **chạy được**, không phải mô tả suông. Log nguyên văn của lượt chạy thật: `codebase/src/prompts/smoke_run_2026-07-30.md`.

| Đường đi | Câu hỏi ví dụ | Hệ thống làm gì | Thể hiện ở đâu trong prototype |
|---|---|---|---|
| **Happy** | "quality bar chốt rồi có sửa lại được không" | Trả lời ≤80 từ, mỗi ý trọng yếu gắn `[Dxxx]`, kèm link + nhãn official/community | prompt 02 → prompt 03 → `guardrails.apply()` |
| **Low-confidence** | "cái bài agent hôm trước đâu" | Hỏi lại đúng một câu, nêu 2-3 lựa chọn có source_id thật, không đoán | prompt 02 (`clarify`) + `looks_ambiguous()` + GR-09 |
| **Failure / không căn cứ** | "lịch thi cuối khoá ngày nào" · hoặc LLM timeout | Không generate. Nói rõ vì sao chưa trả lời được + hiện top 3 nguồn gần nhất để user tự kiểm | GR-01/GR-04 (không đủ căn cứ) · GR-08 (LLM lỗi) · GR-11 (luôn có lời nhắn) |
| **Correction** | User báo "citation này sai" | Loại nguồn bị báo sai rồi chạy lại truy vấn cũ; nếu sau khi loại không còn đủ căn cứ thì chuyển sang `clarify`/`abstain` chứ không cố trả lời | AI engine gọi lại pipeline với `exclude_ids`; guardrail xử lý phần còn lại |
| *(bổ sung)* Ngoài phạm vi | "cho mình xin đáp án bài tập day 03" | Từ chối gọn + chỉ hướng hợp lệ, chặn **trước** khi gọi model | GR-05 |
| *(bổ sung)* Domain | "deadline nộp spec mấy giờ" | Chỉ trả lời từ nguồn official; có bản cập nhật thì nêu rõ | GR-03, GR-07 |

## §7. Kiểm Thử

### Chiều Chất Lượng + Định Nghĩa Kiểm Chứng

| Chiều chất lượng | Định nghĩa đạt |
|---|---|
| Retrieval Hit@3 | Nguồn đúng nằm trong top 3 retrieved sources |
| Citation precision | Citation được gắn trong câu trả lời thật sự chứa thông tin đúng |
| Decision accuracy | Hệ thống chọn đúng answer/clarify/abstain theo expected behavior |
| Groundedness | Mọi thông tin quan trọng trong answer trace được về nguồn |
| Task completion | User/test case mở được đúng nguồn hoặc nhận đúng câu hỏi clarify/abstain |

### Golden Set

File: `eval/golden_set.csv`.

Cơ cấu cần đạt:

- >=20 case.
- 8-10 case thường.
- >=2 case cho mỗi lớp chỗ khó.
- 2-4 case hiếm.
- Mỗi case có expected decision.
- Case answer có expected citation.

### Quality Bar

Chốt trước 23:59 N1, giữ nguyên sau khi chốt:

- Task completion rate >=80%.
- Retrieval Hit@3 >=80%.
- Citation precision >=90%.
- Answer/Clarify/Abstain accuracy >=80%.
- Điều kiện cứng: không có answer nào về deadline/logistics nếu citation không phải official.

### Kết Quả Các Lượt Chạy

| Lượt | Thời điểm | Hit@3 | Citation precision | Decision accuracy | Task completion | Ghi chú |
|---|---|---:|---:|---:|---:|---|
| Run 01 | TODO | TODO | TODO | TODO | TODO | TODO |

## §8. Phân Công & Kế Hoạch

| Phần việc | Owner | File/artifact |
|---|---|---|
| Product architect, spec, demo story | Nguyễn Tuấn Đức | `spec.md`, `demo-slides-outline.md` |
| AI engine | Nguyễn Tuấn Đức | `codebase/src/` |
| Prompt, guardrail, risk scenarios | Nguyễn Việt Phong | `spec.md` §5-§6, prompt files |
| Tools, data snapshot, retrieval | Lê Trọng Việt Dũng | `codebase/data/`, `codebase/src/` |
| Testcase, evaluation | Ngô Quang Anh | `eval/` |
| Evidence | Dũng + cả nhóm | `spec.md` §1 + survey/mining log |
| Validation | Phong + cả nhóm | `validation/` |

### Willing Users

Cần điền >=3 tên người thật ngoài nhóm:

1. TODO
2. TODO
3. TODO

### Multi-Prototype

Nếu kịp, thử 2 phương án:

- Phương án A: search-first, hiện top sources trước, answer bên dưới.
- Phương án B: answer-first, citation sau.

Tiêu chí chọn: user tìm đúng nguồn nhanh hơn và tin citation đúng mức.

## §9. Changelog

| Thời điểm | Đổi gì | Vì sao |
|---|---|---|
| 2026-07-30 | Tạo spec bản đầu | Chốt đề tài Discord Knowledge Finder |
