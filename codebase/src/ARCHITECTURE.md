# Architecture - Discord Knowledge Finder

## Nguyên Tắc Triển Khai

Triển khai theo deterministic RAG workflow bằng plain Python functions/classes. MVP không dùng LangGraph hoặc multi-agent để giữ luồng dễ debug, dễ test và dễ chia việc.

Ưu tiên theo thứ tự:

1. Metadata và citation đúng.
2. Chunking đúng ranh giới message/thread.
3. Hybrid retrieval đủ tốt: dense + BM25 + RRF.
4. Authority routing rõ giữa official/community.
5. Sufficiency gate: `ANSWER` / `CLARIFY` / `ABSTAIN`.
6. Citation verification bằng code.
7. LLM chỉ viết câu trả lời grounded sau hard rules.

## Luồng Chính

```text
Discord Gateway / REST / snapshot / manual sync
  -> Sync Orchestrator
  -> ingestion normalize announcement/thread/message
  -> semantic chunking
  -> embedding + Qdrant upsert
  -> fresh indexed corpus

User query
  -> query understanding + source routing
  -> scope resolution + optional "sync needed" hint
  -> hybrid retrieval + RRF
  -> sufficiency gate
  -> grounded generation
  -> citation verification
  -> final response
```

## Fresh-Index RAG

Hệ thống chốt Fresh-Index RAG để giảm rủi ro phụ thuộc Discord message search/tool lookup:

1. `Freshness layer`: sync dữ liệu mới từ các channel/thread đã allowlist vào corpus. Nguồn có thể đến từ snapshot, manual `Sync now`, scheduled sync hoặc Gateway event nếu kịp.
2. `RAG layer`: mọi câu hỏi retrieve từ indexed corpus đã normalize/chunk/embedding. Answer không đọc raw Discord API response.

Discord connector không được dùng như agent tool để LLM đọc Discord rồi trả lời trực tiếp. Connector chỉ có quyền fetch/sync nguồn vào corpus; sau đó pipeline vẫn phải chạy retrieval, sufficiency gate và citation verification.

```text
scheduled/manual sync:
    fetch allowed channels/threads
    normalize + chunk
    upsert changed sources into Qdrant
user query:
    resolve scope
retrieve from Qdrant + BM25
answer / clarify / abstain
```

## Routing Và User Control

Routing mặc định là `Auto`:

- `official`: deadline, lịch học, link Zoom, cách nộp, quy định, "hôm nay", "mới nhất". Route này yêu cầu `authority=official` và retrieve trong official channels đã sync.
- `sharing_discovery`: công cụ, repository, tài liệu tham khảo, kinh nghiệm, "có bài nào nói về...". Route này ưu tiên indexed RAG vì giá trị chính là semantic discovery.
- `thread_summary`: user chọn hoặc truyền `thread_id`; engine filter đúng thread và không cần global retrieval.
- `ambiguous`: thiếu loại nguồn/scope; engine trả `CLARIFY` thay vì đoán.

UI hoặc Discord bot có thể gửi user override:

```json
{
  "question": "Link Zoom tối nay ở đâu?",
  "mode": "auto|official|sharing|selected_channel",
  "scope": {
    "guild_id": "...",
    "course": "K4",
    "category": "thong_bao_chung|ly_thuyet|thuc_hanh_lab|venture_arena",
    "room": "D302|D305|null",
    "channel_ids": ["..."],
    "thread_id": null
  }
}
```

Override chỉ hợp lệ khi channel/thread nằm trong allowlist hoặc được admin approve. Nếu user chọn scope ngoài allowlist, engine trả `ABSTAIN`/out-of-scope và không sync/retrieve scope đó.

## Sharing Discovery Vs Official Freshness

Hai lane có vai trò khác nhau:

- `Sharing Forum`: RAG là phần có giá trị nhất. User thường hỏi bằng nhu cầu mơ hồ, không trùng tiêu đề thread. Engine có thể rewrite query, mở rộng keyword có kiểm soát, hybrid retrieve và đề xuất 2-3 thread liên quan nhất.
- `Announcement`: freshness quan trọng hơn. Scheduled/manual sync giúp cập nhật index trước khi hỏi hoặc trước phiên demo. Answer vẫn chỉ sinh từ retrieved official chunks đã verify.

Vì vậy, Discord connector không thay thế RAG. Connector là data sync layer; RAG + sufficiency + citation verifier mới là answer path.

## Discord Sync Policy

| Nguồn | Trigger chính | Reconciliation | Ghi chú |
|---|---|---|---|
| `thong-bao-chung` official | Manual `Sync now`, scheduled sync | 1-3 phút/lần khi demo hoặc trước phiên học | Ưu tiên freshness vì có deadline/link/lịch |
| `ly-thuyet` / `Lec-D302` | Manual `Sync now`, scheduled sync | 3-5 phút/lần | Link bài giảng, lịch buổi học, tài liệu lớp |
| `thuc-hanh-lab` / `Lab-D305` | Manual `Sync now`, scheduled sync | 3-5 phút/lần | Link nộp lab, hướng dẫn thực hành, deadline lab |
| `chia-se` / `venture-arena` forum/thread | Manual sync, scheduled sync | 10-15 phút/lần | Phù hợp indexed RAG, ít gấp hơn |
| Archived threads | Không realtime | 6-24 giờ/lần | Tránh scan rộng và tốn quota |

Sync phải incremental:

- Lưu `last_message_id` hoặc `last_synced_at` theo channel.
- Tạo `source_id` ổn định từ Discord ids.
- Tính `content_hash`; nếu không đổi thì không embedding lại.
- Khi source đổi, xóa/upsert lại các vector của source đó trong Qdrant.
- Chỉ sync channel/thread nằm trong allowlist/admin-approved scope.

## Scope Registry

Để route đúng các channel theo khóa/category/lớp/phòng, backend cần một registry cấu hình được. Registry phản ánh cấu trúc Discord nhiều lớp:

```text
Lớp học - Khóa 4
  -> thông-báo-chung
  -> lý-thuyết
      -> Lec-D302
  -> thực-hành-lab
      -> Lab-D305
  -> venture-arena
```

```json
{
  "guild_id": "example_guild",
  "channels": [
    {
      "channel_id": "1527920171963125953",
      "name": "thong-bao-chung",
      "source_kind": "announcement",
      "authority": "official",
      "course": "K4",
      "category": "thong_bao_chung",
      "room": null,
      "allow_search": true,
      "allow_sync": true
    },
    {
      "channel_id": "1527920171963125960",
      "name": "Lec-D302",
      "source_kind": "announcement",
      "authority": "official",
      "course": "K4",
      "category": "ly_thuyet",
      "room": "D302",
      "allow_search": true,
      "allow_sync": true
    },
    {
      "channel_id": "1527920171963125999",
      "name": "venture-arena",
      "source_kind": "sharing_thread",
      "authority": "community",
      "course": "K4",
      "category": "venture_arena",
      "room": null,
      "allow_search": true,
      "allow_sync": true
    }
  ]
}
```

Query routing dùng registry theo thứ tự:

1. Ưu tiên scope user chọn nếu hợp lệ.
2. Nếu query chứa K3/K4, lý thuyết/thực hành/lab hoặc tên phòng, map vào registry.
3. Nếu user profile có default course/category/room, dùng làm default.
4. Nếu vẫn có nhiều scope official khả dĩ cho câu high-risk, trả `CLARIFY`.

## Discord Sync Connector Capability

Connector Discord nên gom các thao tác sau thành API nội bộ phục vụ ingestion:

- `list_allowed_channels(guild_id)`: liệt kê channel sau allowlist.
- `fetch_recent_messages(channel_id, after_message_id, limit)`: lấy message mới để sync.
- `list_forum_threads(channel_id)`: lấy active/archived threads của forum/channel chia sẻ.
- `fetch_thread(thread_id)`: lấy post chính và replies.
- `sync_selected_scope(scope)`: sync tất cả channel/thread trong scope UI đang chọn.

Không đặt `search_messages` của Discord làm dependency bắt buộc. Search thật nằm ở hệ thống mình: BM25 + embedding + Qdrant trên dữ liệu đã sync. Nếu sau này Discord search dùng được, chỉ dùng như tiện ích debug hoặc hỗ trợ ingestion, không đổi answer path.

## API Contract Dự Kiến

Nhóm API hỏi đáp:

- `POST /api/chat`: chạy query understanding, scope resolution, RAG, answer/clarify/abstain.
- `POST /api/retrieve`: debug retrieval, trả ranking và chunk/source metadata.
- `GET /api/health`: kiểm tra OpenAI, Qdrant, snapshot/sync state.

Nhóm API sync:

- `GET /api/discord/channels`: liệt kê channel bot thấy được sau khi lọc allowlist.
- `POST /api/sync/recent-announcements`: sync các message official mới.
- `POST /api/sync/channel/{channel_id}`: sync channel đã approve.
- `POST /api/sync/thread/{thread_id}`: sync lại một thread cụ thể.
- `POST /api/sync/selected-scope`: sync theo scope UI đang chọn.
- `POST /api/sync/course/{course}`: sync các channel allowlist của một khóa.
- `GET /api/sync/jobs/{job_id}`: xem trạng thái job sync nếu chạy async.

Response `/api/chat` tối thiểu:

```json
{
  "decision": "ANSWER",
  "answer": "...",
  "citations": [],
  "results": [],
  "query_analysis": {},
  "metrics": {
    "latency_ms": 0,
    "model": "gpt-5-nano",
    "embedding_model": "text-embedding-3-small",
    "vector_store": "qdrant",
    "sync_status": "fresh|stale|syncing|failed|not_configured"
  }
}
```

## Cấu Trúc Code

```text
src/
+-- core/
|   +-- schemas.py
|   +-- policy.py
|   +-- scope.py
|   +-- sufficiency.py
|   +-- citation_verifier.py
|   +-- trace_logger.py
|   +-- text_utils.py
|   +-- env.py
+-- sync/
|   +-- normalizer.py
|   +-- snapshot_store.py
|   +-- discord_connector.py
+-- ingestion/
|   +-- loader.py
|   +-- chunking.py
+-- retrieval/
|   +-- lexical.py
|   +-- embeddings.py
|   +-- qdrant_store.py
|   +-- hybrid.py
+-- generation/
|   +-- response_builder.py
+-- llm/
|   +-- interfaces.py
|   +-- prompting.py
|   +-- openai_compatible.py
+-- engine.py
+-- cli.py
+-- engine_cli.py
+-- discord_sync_cli.py
+-- eval_runner.py
```

## Data Schema Hai Lớp

`SourceDocument` là đơn vị nội dung gốc: một announcement message hoặc một sharing thread hoàn chỉnh.

`Chunk` là đơn vị được embedding, retrieve và citation. Chunk không trộn nội dung của hai message hoặc hai tác giả khác nhau.

`chunk_kind` gồm:

- `announcement`
- `thread_post`
- `thread_reply`
- `thread_summary`

Mỗi chunk bắt buộc giữ metadata:

- `source_id`
- `authority`
- `source_kind`
- `guild_id`
- `channel_id`
- `thread_id`
- `message_id`
- `thread_title`
- `external_urls`
- `discord_deep_link`

## Chunking

- Không chunk fixed-size mù quáng.
- Ưu tiên ranh giới message, paragraph, heading và bullet.
- Announcement ngắn dưới khoảng 320 token giữ nguyên.
- Announcement dài chunk khoảng 250-350 token, overlap khoảng 40 token.
- Thread post chính ngắn giữ nguyên; nếu dài chunk khoảng 250-350 token.
- Reply ngắn giữ nguyên một message.
- Reply quá ngắn bổ sung thread title và parent context vào `embedding_text`, nhưng `display_text` vẫn giữ nguyên nội dung gốc.
- Không tách external URL khỏi câu mô tả link.
- Có thể tạo thêm `thread_summary` để tìm đúng bài, đồng thời giữ message-level chunks để trả lời và citation đúng đoạn.

## Embedding Và Vector Store

Baseline demo/deploy:

- Provider: OpenAI-compatible embeddings.
- Model mặc định: `text-embedding-3-small`.
- Dimension lấy từ vector trả về; mặc định kỳ vọng 1536.
- Normalize vector và dùng cosine similarity.
- Không cần model local, không cần `torch`.

Local optional:

- Provider: `sentence-transformers`.
- Model: `intfloat/multilingual-e5-base`.
- Query thêm prefix `query: `.
- Document thêm prefix `passage: `.

Test/offline:

- Provider: `hashing-test`.
- Chỉ dùng cho unit test/smoke test khi không có API key.
- Không dùng để đánh giá chất lượng retrieval thật.

Vector store:

- `memory`: dense index trong RAM, phù hợp dev/demo nhỏ.
- `qdrant`: Qdrant Cloud/local, phù hợp deploy.
- `auto`: dùng Qdrant khi có `QDRANT_URL`, nếu không thì dùng memory.

## Retrieval

```text
dense top 20
+ BM25 top 20
-> Reciprocal Rank Fusion
-> giới hạn 2-3 chunks/thread
-> top 10-12 candidates
-> optional reranker nếu eval cho thấy cần
-> chọn 3-5 chunks cuối làm context
```

BM25 bổ sung exact match cho deadline, CP1/CP2, tên tool, repository, URL, mã bài và tên riêng.

## Routing

- Deadline, quy định, cách nộp: filter `authority=official`.
- Công cụ, link, repository, kinh nghiệm: ưu tiên `authority=community`.
- Tóm tắt thread: filter đúng `thread_id`, không cần global retrieval.
- Follow-up phải rewrite thành standalone query nhưng vẫn chỉ dùng corpus đã whitelist.

Fallback cho official source:

```text
tìm official source trước
  -> có official chứa thông tin: ANSWER
  -> không có official:
       -> có community source liên quan: ABSTAIN + hiển thị source chưa chính thức
       -> không có source liên quan: ABSTAIN
```

## Hard Rules Trước LLM

1. Deadline/quy định/cách nộp mà không có official source hỗ trợ thì không được `ANSWER`.
2. External URL không xuất hiện trong retrieved source thì không được trả URL.
3. `source_id` không nằm trong retrieved context thì citation không hợp lệ.
4. Community source không được dùng để xác nhận thông tin chính thức.
5. Query quá mơ hồ như "CP2 thế nào?", "bài agent hôm trước?", "có link không?" thì cần `CLARIFY`.
6. Nguồn chỉ cùng chủ đề nhưng không trả lời trực tiếp thì `ABSTAIN` hoặc search fallback.

## Citation Verification

Citation verification phải được thực hiện bằng code:

- `source_id` phải nằm trong retrieved context.
- External URL trả về phải thực sự xuất hiện trong source.
- Deadline hoặc ngày giờ phải xuất hiện trong official source.
- Discord deep link phải được tạo từ đúng `guild_id`, `thread/channel_id` và `message_id`.
- Nếu citation verification fail, không gửi câu trả lời tổng hợp; chuyển sang search fallback.

## Output Schema

```json
{
  "decision": "ANSWER",
  "answer": "Deadline nộp AI Spec là 23:59 ngày 01/08 theo thông báo D001.",
  "citations": [
    {
      "source_id": "D001",
      "chunk_id": "D001-C001",
      "url": "https://discord.com/channels/...",
      "authority": "official",
      "chunk_kind": "announcement"
    }
  ],
  "confidence": "high"
}
```

## Trace Schema

```json
{
  "query": "Deadline CP2 là khi nào?",
  "intent": "find_deadline",
  "required_authority": "official",
  "retrieved_sources": ["D001-C001", "D002-C001"],
  "selected_sources": ["D001-C001"],
  "citation_valid": true,
  "final_decision": "ANSWER",
  "reason_code": null,
  "latency_ms": 0
}
```
