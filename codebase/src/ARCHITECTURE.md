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
Discord snapshot/API data
  -> ingestion normalize announcement/thread/message
  -> semantic chunking
  -> embedding + dense index
  -> BM25 lexical index
  -> query understanding + source routing
  -> hybrid retrieval + RRF
  -> sufficiency gate
  -> grounded generation
  -> citation verification
  -> final response
```

## Cấu Trúc Code

```text
src/
├── core/
│   ├── schemas.py
│   ├── policy.py
│   ├── sufficiency.py
│   ├── citation_verifier.py
│   ├── trace_logger.py
│   ├── text_utils.py
│   └── env.py
├── ingestion/
│   ├── loader.py
│   └── chunking.py
├── retrieval/
│   ├── lexical.py
│   ├── embeddings.py
│   ├── qdrant_store.py
│   └── hybrid.py
├── generation/
│   └── response_builder.py
├── llm/
│   ├── interfaces.py
│   ├── prompting.py
│   └── openai_compatible.py
├── engine.py
├── cli.py
├── engine_cli.py
└── eval_runner.py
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
