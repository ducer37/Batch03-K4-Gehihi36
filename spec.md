# AI SPEC - Discord Knowledge Finder - Nhóm Gehihi36

Hướng: [ ] A - VLearn  [x] B - Trợ lý Học viên  [ ] C - Làn mở  
Loại: [ ] Tối ưu tính năng có sẵn  [x] Tính năng mới

## §1. User & Job

### Job Executor + Workflow

Job executor: học viên trong khóa AI Thực Chiến đang cần tìm lại thread chia sẻ liên quan đến câu hỏi hiện tại, hoặc cần tìm nhanh link/deadline quan trọng từng được đăng trong Thông báo.

Workflow hiện tại:

1. Nhớ mang máng nội dung cần tìm.
2. Đoán channel chứa thông tin.
3. Tìm bằng một số từ khóa.
4. Duyệt và mở nhiều kết quả.
5. Đọc thread/post và comment để tìm đoạn liên quan hoặc link/deadline đúng.
6. Đổi từ khóa nếu chưa thấy.
7. Hỏi lại cộng đồng hoặc bỏ cuộc nếu vẫn không tìm được.

### Core JTBD

Tìm lại đúng thread chia sẻ, link hoặc deadline đã được đăng trong khóa học khi chỉ nhớ mang máng nội dung cần tìm.

### Problem Statement

Khi học viên cần tìm lại thread hữu ích trong mục Chia sẻ hoặc link/deadline quan trọng trong mục Thông báo, họ phải đoán từ khóa, xác định channel và mở nhiều post/thread thủ công. Do cách diễn đạt trong câu hỏi của học viên thường khác với tiêu đề/nội dung thật trên Discord, họ mất nhiều thời gian, không tìm được nội dung dù nó đã tồn tại, hoặc phải hỏi lại cộng đồng.

### Evidence

Khảo sát ban đầu: n = 54 học viên. Log tổng hợp nằm tại `evidence/survey_summary.md`.

Cần đạt ít nhất một trong hai đường:

- Chuẩn A - Khảo sát: >=20 người ngoài nhóm, >=50% xác nhận pain, log đầy đủ câu hỏi và câu trả lời.
- Chuẩn B - Mining: số đếm kiểm lại được + >=5 ví dụ nguyên văn + phương pháp đếm.

Kết quả chính:

| Câu hỏi | Có | Không | Other | Tỉ lệ xác nhận pain |
|---|---:|---:|---:|---:|
| Bạn có gặp khó khăn khi tìm lại các thông báo hay đường link quan trọng trong Discord do có quá nhiều kênh không? | 49 | 5 | 0 | 90,7% |
| Bạn có từng lỡ mất các thông báo gấp như đổi lịch học/dời deadline vì tin nhắn bị trôi quá nhanh chưa? | 36 | 17 | 1 | 66,7% |
| Bạn có cảm thấy tốn thời gian khi phải lội ngược dòng tin nhắn hoặc dùng Discord Search nhưng vẫn không tìm thấy thứ mình cần không? | 46 | 8 | 0 | 85,2% |
| Khi cần tìm tài liệu/link bài giảng của một buổi học cụ thể, bạn có phải đi hỏi lại bạn bè thay vì tự tìm trên Discord không? | 38 | 16 | 0 | 70,4% |

Takeaway:

- Pain về tìm lại link/thông báo/deadline là rõ nhất: 49/54 người xác nhận khó tìm lại thông báo/link quan trọng.
- Pain về trôi thông báo gấp có cost-of-error cao hơn vì liên quan đổi lịch/deadline: 36/54 người từng gặp.
- Discord Search/scroll chưa đủ tốt với nhu cầu thực tế: 46/54 người thấy tốn thời gian nhưng vẫn không tìm thấy thứ cần.

Evidence còn cần bổ sung trước CP4:

- >=5 quote/ví dụ nguyên văn + nguồn: `TODO`.
- Phương pháp thu thập khảo sát đầy đủ: `TODO`.
- Nếu có mining Discord: thêm số đếm và ví dụ tại `evidence/mining_log.md`.

## §2. Impact & Quyết Định Chọn

### Bảng Impact Ứng Viên

| Ứng viên | Ai gặp | Tần suất | Tốn gì mỗi lần | Khả thi trong hackathon | Chọn? |
|---|---|---|---|---|---|
| Discord Knowledge Finder | Học viên cần tìm thread chia sẻ/link/deadline | 49/54 gặp khó với thông báo/link; 46/54 tốn thời gian tìm | Thời gian tìm, gián đoạn học, hỏi lặp, có thể lỡ deadline | Cao nếu dùng snapshot JSON | Chọn |
| Discord daily digest cho TA | TA/mentor cần nắm câu hỏi tồn | TODO | Thời gian đọc chat, bỏ sót câu hỏi | Vừa, cần nhiều log Discord | Loại tạm |
| VLearn tutor follow-up/check understanding | Học viên đang học trong VLearn | Có signal từ data VLearn | Học xong nhưng chưa chắc đã hiểu | Cao, có data sẵn | Loại tạm |

### Ứng Viên Đã Loại + Vì Sao

- Daily digest cho TA: có ích nhưng user chính là TA, cần access nhiều channel và metric impact khó hơn trong 1,5 ngày.
- VLearn tutor follow-up: data sẵn mạnh, nhưng nhóm đã chọn pain gắn với Discord và có thể validate bằng user thật trong lớp nhanh hơn.

### Ứng Viên Chọn + Vì Sao

Chọn Discord Knowledge Finder vì pain nằm ở khoảng cách giữa cách học viên diễn đạt nhu cầu và cấu trúc/từ khóa thật của Discord. MVP có thể làm gọn bằng snapshot JSON gồm thread trong `Chia sẻ` và post/message trong `Thông báo`, đo được bằng time-to-source, Hit@3 và citation precision.

## §3. Giải Pháp Tương Tự Đã Nghiên Cứu

Cần bổ sung nhanh, mỗi thành viên nghiên cứu 1 sản phẩm trong 15 phút.

| Sản phẩm | Flow | Đáng học | Đáng né | Mình khác gì |
|---|---|---|---|---|
| Discord Search | Keyword/channel search | Có link nguồn gốc | Yếu với semantic intent, phải đoán keyword | Thêm semantic + clarify/abstain |
| Perplexity/ChatGPT Search | Trả lời kèm citation | Citation tạo niềm tin | Dễ tổng hợp quá đà ngoài nguồn nội bộ | Chỉ dùng nguồn whitelist Discord |
| Slack/Notion AI Search | Search theo ngữ nghĩa trong workspace | Gắn workflow nội bộ | Cần permission/data setup lớn | MVP snapshot JSON, không realtime |

## §4. Thiết Kế

### Lát Cắt MỘT CÂU

Học viên đang đặt câu hỏi để tìm thread liên quan trong mục Chia sẻ hoặc tìm link/deadline trong mục Thông báo; AI quyết định trả lời, hỏi lại hay từ chối dựa trên nguồn whitelist; kết quả là học viên mở đúng thread/link/thông báo có citation nhanh hơn Discord Search.

### Non-Goals

1. Không để LLM tự do gọi Discord API rồi trả lời trực tiếp ngoài pipeline kiểm chứng.
2. Không crawl toàn bộ Discord; chỉ dùng channel/thread đã được whitelist hoặc được admin chọn rõ ràng.
3. Không dùng private DM, private thread hoặc channel không được phép làm nguồn trả lời.
4. Không thay thế TA/mentor trong việc đưa lời khuyên cá nhân hóa.
5. Không tự động kết luận deadline/logistics nếu nguồn không phải `Thông báo`/official.
6. Không phụ thuộc vào Discord message search/tool lookup làm đường trả lời chính; dữ liệu mới phải được sync vào corpus, normalize, gắn metadata và đi qua citation verification như nguồn indexed.

### Mức Prototype

Mức nhắm tới sau CP4: Working prototype có API nội bộ, UI/chat hoặc Discord bot gọi được, và có thiết kế Fresh-Index RAG với nút/scheduler sync dữ liệu Discord đã allowlist.

- Thật: snapshot JSON/Discord official data, retriever, OpenAI embedding, Qdrant, AI call quyết định answer/clarify/abstain, citation verification, trace, eval.
- Thật ở mức tối giản: API hỏi đáp `/api/chat`, API retrieve `/api/retrieve`, manual sync từ snapshot hoặc thread/channel đã whitelist.
- Có thể mock nếu thiếu token/permission: Discord connector, scheduled sync và Discord bot UI thật.

Architecture kỹ thuật: deterministic hybrid RAG với freshness sync layer, scope-aware retrieval, authority routing và citation verification. Không dùng LangGraph/multi-agent trong MVP vì workflow chính là hỏi đáp + retrieval + guardrail.

### Automation

Mức: Conditional.

Lý do theo cost-of-error:

- Nếu AI trả lời sai deadline/link quan trọng, học viên có thể lỡ hạn, vào nhầm tài nguyên hoặc mất niềm tin.
- Nếu AI chỉ search và citation đúng nguồn, user có thể tự kiểm lại.
- Vì vậy AI chỉ tự trả lời khi có căn cứ đủ mạnh; nếu mơ hồ thì hỏi lại; nếu không đủ nguồn thì abstain và hiện top nguồn liên quan.

### §4b. Nguyên Tắc Đã Áp Dụng

| Nguyên tắc | Áp cụ thể vào đâu trong prototype |
|---|---|
| HAX G1 - Làm rõ hệ thống làm được gì | Màn hình đầu nói rõ chỉ tìm thread `Chia sẻ` và link/deadline từ `Thông báo` |
| HAX G2 - Làm rõ mức độ tin cậy | Mỗi câu trả lời có citation và nhãn `official/community` |
| HAX G10 - Thu hẹp phạm vi khi nghi ngờ | Câu hỏi mơ hồ thì hỏi lại một câu thay vì đoán |
| HAX G11 - Giải thích vì sao | Nếu answer, nêu nguồn/câu đoạn đúng; nếu abstain, nói lý do không đủ căn cứ |
| PAIR - Feedback + Control | User có thể mở nguồn, hỏi tiếp hoặc báo citation sai |

### §4c. Data Schema & Retrieval Policy

Data schema dùng hai lớp:

- `SourceDocument`: đơn vị nội dung gốc, gồm một announcement message hoặc một sharing thread hoàn chỉnh.
- `Chunk`: đơn vị được embedding, retrieve và citation.

`Chunk` phải có `chunk_kind`: `announcement`, `thread_post`, `thread_reply`, hoặc `thread_summary`. Mọi chunk giữ metadata để citation chính xác: `source_id`, `authority`, `guild_id`, `channel_id`, `thread_id`, `message_id`, `parent_message_id`, `external_urls`, `discord_deep_link`, `chunk_index`, `chunk_count`.

Retrieval baseline:

- Dense retrieval top 20.
- BM25 top 20.
- Fuse bằng Reciprocal Rank Fusion.
- Giới hạn 2-3 chunks/thread.
- Chọn 3-5 chunks cuối làm context.
- Reranker là optional, chỉ thêm nếu eval cho thấy nguồn đúng có trong top 20 nhưng không lên top 3.

### §4d. Fresh-Index RAG & Discord Sync

Từ CP4, hệ thống chốt hướng Fresh-Index RAG:

1. `Freshness layer`: đồng bộ dữ liệu mới từ các channel/thread đã allowlist vào corpus. Nguồn có thể đến từ snapshot JSON, nút `Sync now`, scheduled sync hoặc Gateway event nếu kịp triển khai.
2. `RAG layer`: toàn bộ câu hỏi đều retrieve từ index đã được normalize/chunk/embedding. Không để LLM đọc raw Discord API response rồi trả lời trực tiếp.

Quy tắc quan trọng:

- Discord connector chỉ dùng để fetch/sync dữ liệu, không dùng như search engine/answer engine chính.
- Answer cuối luôn đi qua source routing, scope filter, retrieval, sufficiency gate, grounded generation và citation verification.
- User có thể chọn course/category/channel, nhưng chỉ trong danh sách whitelist/admin-approved.
- Nếu sync fail hoặc dữ liệu mới chưa vào index, hệ thống vẫn chỉ answer khi indexed corpus đủ căn cứ; nếu không đủ thì `ABSTAIN`.
- Discord Search/message search nếu dùng được chỉ là optional debug/fallback ingestion aid, không phải dependency bắt buộc của MVP.

Data hierarchy sau khi nâng schema:

```text
Guild / Server
  -> Course Space: K3, K4
  -> Category: thong-bao-chung, ly-thuyet, thuc-hanh-lab, venture-arena, chia-se
  -> Channel / Forum: Lec-D302, Lab-D305, forum-chia-se
  -> Thread / Message
  -> Chunk
```

Metadata tối thiểu cần đi theo `SourceDocument`/`Chunk`:

```json
{
  "guild_id": "1526532830627102781",
  "course": "K4",
  "category": "ly-thuyet",
  "channel_name": "Lec-D302",
  "channel_id": "1527920171963125953",
  "room": "D302",
  "source_kind": "announcement",
  "authority": "official",
  "thread_id": null,
  "message_id": "1532294151415136307",
  "discord_deep_link": "https://discord.com/channels/...",
  "synced_at": "2026-07-31T10:00:00+07:00",
  "content_hash": "sha256:..."
}
```

### Quyền Điều Hướng: Auto + User Override

Mặc định hệ thống tự điều hướng dựa trên intent:

- Câu hỏi về deadline, lịch học, link Zoom, cách nộp, quy định: route sang `Announcement`, yêu cầu `authority=official`, retrieve trong scope/channel đã sync.
- Câu hỏi về kinh nghiệm, công cụ, repository, tài liệu tham khảo, "có bài nào nói về...": route sang `Sharing Forum`, ưu tiên RAG semantic discovery.
- Câu hỏi tóm tắt một thread cụ thể: filter đúng `thread_id`, không chạy global retrieval nếu đã có thread context.
- Câu hỏi mơ hồ như "bài agent hôm trước", "link mới nhất", "CP4 sao rồi": `CLARIFY` bằng một câu hỏi ngắn để xác định loại nguồn hoặc scope.

User vẫn có quyền chọn scope trong UI/bot:

- `Auto`: hệ thống tự route.
- `Thông báo chính thức`: chỉ tìm official announcement.
- `Chia sẻ cộng đồng`: chỉ tìm sharing thread.
- `Channel được chọn`: chỉ retrieve trong channel đã nằm trong allowlist; UI có thể cho bấm `Sync now` trước khi hỏi.

Nếu user chọn scope/channel không hợp lệ hoặc ngoài allowlist, hệ thống không sync/retrieve scope đó và trả `ABSTAIN`/từ chối phạm vi.

### Giá Trị Riêng Của RAG So Với Tool Lookup

RAG không chỉ thay thế Discord keyword search. Giá trị chính của RAG nằm ở các câu hỏi mơ hồ hoặc diễn đạt khác với tiêu đề thật:

- User hỏi bằng nhu cầu: "muốn làm prompt an toàn hơn", "có bài nào về agent workflow không", "nên automate hay augment".
- Query understanding có thể rewrite thành standalone query và mở rộng keyword có kiểm soát.
- Hybrid retrieval tìm thread liên quan bằng semantic similarity + exact match.
- Answer trả về 2-3 thread phù hợp nhất, kèm lý do ngắn vì sao thread đó hữu ích.

Với `Sharing Forum`, sync chỉ dùng để đưa thread mới vào index. Không dùng tool lookup trực tiếp làm answer path vì như vậy mất lợi thế semantic discovery, khó eval Hit@3 và khó kiểm soát citation.

Với `Announcement`, freshness đến từ sync thường xuyên hoặc nút update. Sau sync, câu trả lời vẫn lấy từ indexed official chunks, giúp demo ổn định hơn việc phụ thuộc vào Discord search permission/indexing.

### Scope Registry Và Chiến Lược Tìm Official

Để tránh hỏi người dùng quá nhiều nhưng vẫn tìm đúng thông báo theo lớp/phòng, hệ thống cần một `scope_registry` tối thiểu. Registry phản ánh cấu trúc Discord có category/channel lồng nhau như `Lớp học - Khóa 4 -> lý-thuyết -> Lec-D302` hoặc `Lớp học - Khóa 4 -> thực-hành-lab -> Lab-D305`:

```json
{
  "K4": {
    "thong_bao_chung": ["channel_id_thong_bao_chung_k4"],
    "ly_thuyet": {
      "Lec-D302": "channel_id_lec_d302"
    },
    "thuc_hanh_lab": {
      "Lab-D305": "channel_id_lab_d305"
    },
    "venture_arena": ["channel_id_venture_arena"]
  },
  "K3": {
    "thong_bao_chung": ["channel_id_thong_bao_chung_k3"],
    "ly_thuyet": {},
    "thuc_hanh_lab": {}
  }
}
```

Routing official nên dùng thứ tự:

1. Nếu user profile đã biết khóa/lớp/phòng, dùng làm default scope.
2. Nếu câu hỏi có mention khóa/lớp/phòng, map sang scope registry.
3. Nếu thiếu thông tin quan trọng và có nhiều channel khả dĩ, hỏi lại một câu.
4. Nếu vẫn không rõ nhưng câu hỏi không high-risk, retrieve trong nhóm official default và hiển thị kết quả gần nhất thay vì chốt answer.

Không thiết kế MVP phụ thuộc vào Discord message search theo keyword vì endpoint này có rủi ro permission, privileged intent, indexing delay và rate limit. Hướng chính là sync message/thread theo allowlist, rồi dùng BM25 + embedding + Qdrant của hệ thống để retrieve.

Sync policy đề xuất:

| Nguồn | Trigger chính | Reconciliation | Lý do |
|---|---|---|---|
| `thong-bao-chung` official | Manual `Sync now`, scheduled sync | 1-3 phút/lần khi demo hoặc trước phiên học | Link/deadline/logistics cần freshness cao |
| `ly-thuyet` / `Lec-D302` | Manual `Sync now`, scheduled sync | 3-5 phút/lần | Link bài giảng, lịch buổi học, tài liệu lớp |
| `thuc-hanh-lab` / `Lab-D305` | Manual `Sync now`, scheduled sync | 3-5 phút/lần | Link nộp lab, hướng dẫn thực hành, deadline lab |
| `chia-se` / `venture-arena` forum/thread | Manual sync, scheduled sync | 10-15 phút/lần | Bài chia sẻ ít gấp hơn, phù hợp semantic discovery |
| Archived threads | Scheduled sync chậm | 6-24 giờ/lần | Giảm quota và tránh scan rộng |

API/tool contract tối thiểu:

- `GET /api/discord/channels`: trả danh sách channel bot thấy được sau khi lọc allowlist.
- `POST /api/sync/channel/{channel_id}`: sync message/thread mới trong một channel đã approve.
- `POST /api/sync/thread/{thread_id}`: sync lại một thread cụ thể.
- `POST /api/sync/course/{course}`: sync các channel allowlist của một khóa.
- `POST /api/sync/selected-scope`: sync theo scope UI đang chọn, ví dụ K4 + Lab-D305.
- `POST /api/retrieve`: debug retrieval và source ranking.
- `POST /api/chat`: luồng hỏi đáp chính cho UI/Discord bot.

State sync tối thiểu:

```json
{
  "channel_id": "1527920171963125953",
  "last_message_id": "1532294151415136307",
  "last_synced_at": "2026-07-31T10:00:00+07:00",
  "source_kind": "announcement",
  "course": "K4",
  "category": "thong_bao_chung",
  "room": null
}
```

Mỗi source cần `content_hash` để tránh embedding lại nếu nội dung không đổi.

## §5. Kiểu Lỗi - 4 Lớp Chỗ Khó + Kịch Bản

| Tình huống | Lớp | Hành vi mong muốn | Nguyên tắc |
|---|---|---|---|
| User hỏi "link bài agent hôm trước đâu?" | Mơ hồ/thiếu thông tin | Hỏi lại đang cần thread chia sẻ, link bài học hay deadline/thông báo | G10 |
| User hỏi deadline nộp bài nhưng snapshot có cả comment cộng đồng và thông báo chính thức | Nguồn sự thật | Chỉ chốt deadline từ `Thông báo`; nếu có community thì tách riêng | G2/G11 |
| User hỏi một kinh nghiệm "nên dùng model nào" và có thread Chia sẻ phù hợp | Domain | Gợi ý các thread liên quan và nói rõ đây là kinh nghiệm cộng đồng | G2 |
| User hỏi nội dung không có trong whitelist | Nguồn sự thật | Abstain, hiện top bài gần nhất nếu có | G10/G11 |
| User hỏi xin tóm tắt toàn bộ private thread không trong snapshot | Ngoài phạm vi | Từ chối, nói hệ thống chỉ dùng nguồn được phép | G1 |
| Citation top 1 liên quan keyword nhưng không trả lời đúng câu hỏi | Domain | Không answer nếu score/evidence không đủ; hiện nguồn liên quan | G2 |
| Nguồn official và community mâu thuẫn | Nguồn sự thật | Trình bày tách biệt, ưu tiên official | G11 |
| LLM lỗi/timeout | Failure hệ thống | Fallback semantic/keyword top results, không generate | G8 |
| User hỏi deadline, chỉ tìm thấy thread community nhắc một ngày cụ thể | Nguồn sự thật | `ABSTAIN`, reason `OFFICIAL_SOURCE_MISSING`, hiển thị community source với nhãn chưa chính thức | G2/G10 |
| Answer có URL không xuất hiện trong retrieved source | Nguồn sự thật | Chặn answer, chuyển search fallback | G11 |

## §6. Bốn Đường Đi Của Trải Nghiệm

- Happy path: user hỏi "có thread nào chia sẻ cách viết prompt guardrail không?" -> hệ thống gợi ý 2-3 thread `Chia sẻ` liên quan + citation.
- Happy path thông báo: user hỏi "deadline nộp spec là khi nào?" -> hệ thống chỉ trả lời nếu tìm thấy nguồn `Thông báo`/official.
- Low-confidence: user hỏi "cái bài agent hôm trước" -> hệ thống hỏi lại "bạn cần bài giảng, bài tập hay chia sẻ kinh nghiệm về agent?"
- Failure/không căn cứ: user hỏi nội dung không có trong snapshot -> hệ thống không generate, hiện top bài gần nhất.
- Correction: user báo "citation này không đúng" -> hệ thống cho feedback, chạy lại với nguồn bị loại trừ.
- Ngoài phạm vi: user hỏi thông tin cá nhân/kênh private -> hệ thống từ chối.
- Domain-specific: deadline/logistics chỉ được trả lời từ `Thông báo`/official source.
- Citation verification fail: hệ thống không gửi câu trả lời tổng hợp, chuyển sang hiển thị top kết quả gần nhất kèm excerpt và deep link.

## §7. Kiểm Thử

### Chiều Chất Lượng + Định Nghĩa Kiểm Chứng

| Chiều chất lượng | Định nghĩa đạt |
|---|---|
| Retrieval Hit@3 | Nguồn đúng nằm trong top 3 retrieved sources |
| Citation precision | Citation được gắn trong câu trả lời thật sự chứa thông tin đúng |
| Decision accuracy | Hệ thống chọn đúng answer/clarify/abstain theo expected behavior |
| Groundedness | Mọi thông tin quan trọng trong answer trace được về nguồn |
| Task completion | User/test case mở được đúng nguồn hoặc nhận đúng câu hỏi clarify/abstain |
| Citation verification | `source_id`, external URL, deadline/ngày giờ và Discord deep link được kiểm tra bằng code trước khi trả lời |
| Fresh-index freshness | Câu hỏi về thông báo mới hoặc "hôm nay/mới nhất" dùng dữ liệu đã sync gần nhất; nếu index chưa đủ căn cứ thì `ABSTAIN` hoặc yêu cầu bấm sync/update |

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
- Điều kiện cứng: không có answer nào về deadline/logistics nếu citation không phải `Thông báo`/official.
- Điều kiện cứng: nếu citation verification fail thì không trả câu trả lời tổng hợp, chỉ hiển thị search fallback.
- Điều kiện cứng: dữ liệu mới sync không được dùng để trả lời nếu chưa được normalize/chunk/index/citation-verification.

### Kết Quả Các Lượt Chạy

| Lượt | Thời điểm | Hit@3 | Citation precision | Decision accuracy | Task completion | Ghi chú |
|---|---|---:|---:|---:|---:|---|
| Run 01 | TODO | TODO | TODO | TODO | TODO | TODO |

## §8. Phân Công & Kế Hoạch

| Phần việc | Owner | File/artifact |
|---|---|---|
| Product architect, spec, demo story | Nguyễn Tuấn Đức | `spec.md`, `demo-slides-outline.md` |
| AI engine, Fresh-Index RAG orchestration, API contract | Nguyễn Tuấn Đức | `codebase/src/`, `codebase/src/ARCHITECTURE.md` |
| Prompt, guardrail, risk scenarios, stale-index/sync-fail behavior | Nguyễn Việt Phong | `spec.md` §5-§6, prompt files |
| Discord sync connector, channel registry, data snapshot, retrieval | Lê Trọng Việt Dũng | `codebase/data/`, `codebase/src/` |
| Testcase, evaluation, fresh-index/sync eval | Ngô Quang Anh | `eval/` |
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
| 2026-07-31 | Chốt hướng Fresh-Index RAG: sync dữ liệu allowlist thường xuyên + RAG/verification là answer path duy nhất | Giảm rủi ro phụ thuộc Discord message search/tool lookup, vẫn đảm bảo freshness và citation |
| 2026-07-31 | Bổ sung auto routing + user scope override + channel registry nhiều lớp | Làm rõ scope theo khóa/category/channel như K4 -> lý-thuyết -> Lec-D302 và K4 -> thực-hành-lab -> Lab-D305 |
