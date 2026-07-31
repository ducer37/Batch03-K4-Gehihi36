# Codebase Prototype

MVP: Discord Knowledge Finder chạy trên snapshot JSON của các nguồn đã whitelist:

- `Announcement`: tin nhắn thông báo chính thức, dùng cho deadline, quy định, cách nộp, link chính thức.
- `Sharing Forum`: thread chia sẻ của cộng đồng, dùng cho công cụ, repository, tài liệu, kinh nghiệm và bài viết liên quan.

Kiến trúc chi tiết nằm trong `src/ARCHITECTURE.md`. MVP dùng deterministic RAG workflow bằng plain Python functions/classes, không dùng LangGraph hoặc multi-agent.

## Luồng Chạy

```text
user query
  -> normalize
  -> classify intent/source routing
  -> hybrid retrieval: dense + BM25 + RRF
  -> sufficiency gate
  -> ANSWER / CLARIFY / ABSTAIN
  -> grounded answer generation
  -> citation verification bằng code
  -> response kèm Discord citation và external URL gốc
```

## Module

| Module | Owner | Mô tả |
|---|---|---|
| `ingestion/` | Lê Trọng Việt Dũng | Đọc snapshot, normalize announcement/thread/message, tạo chunk và metadata citation |
| `retrieval/` | Lê Trọng Việt Dũng | BM25, OpenAI/local embedding adapter, Qdrant/in-memory dense index, hybrid retrieval, RRF |
| `core/policy.py` | Nguyễn Việt Phong + Nguyễn Tuấn Đức | Phân loại intent, authority routing, nhận diện query mơ hồ |
| `core/sufficiency.py` | Nguyễn Tuấn Đức | Gate đủ căn cứ trước khi answer |
| `generation/` | Nguyễn Tuấn Đức | Template answer/clarify/abstain response |
| `core/citation_verifier.py` | Nguyễn Tuấn Đức + Lê Trọng Việt Dũng | Kiểm tra source_id, URL, deadline/ngày giờ và Discord deep link |
| `core/trace_logger.py` | Nguyễn Tuấn Đức | Lưu trace query, sources, decision, answer |
| `llm/` | Nguyễn Việt Phong + Nguyễn Tuấn Đức | OpenAI-compatible adapter cho grounded answer generation |
| `eval_runner.py` | Ngô Quang Anh | Chạy golden set và tính metric |

## Cài Đặt

Từ thư mục `codebase/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Sau đó sửa `.env`:

```text
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4.1-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

Mặc định demo/deploy dùng OpenAI embedding `text-embedding-3-small` qua HTTP chuẩn, không cần model local, không cần `torch`, không cần `sentence-transformers`.

## Vector Store

Có hai chế độ:

- `memory`: index dense nằm trong RAM của process, phù hợp dev nhanh hoặc demo nhỏ.
- `qdrant`: lưu vector lên Qdrant Cloud/local, phù hợp deploy và tích hợp nhiều request.

Nếu bạn điền Qdrant env và chạy `--vector-store auto`, hệ thống tự dùng Qdrant:

```text
QDRANT_URL=https://your-cluster-url
QDRANT_API_KEY=your-qdrant-api-key
QDRANT_COLLECTION=discord_knowledge_chunks
```

Adapter hiện tại sẽ tạo collection nếu chưa có, upsert chunks khi khởi động retriever, rồi search dense từ Qdrant. Với dữ liệu lớn hơn, nên tách thành job ingest/index riêng thay vì upsert ở mỗi lần start.

## Chạy Retrieval Core

Offline smoke test, không cần API key:

```powershell
python -m src.cli "Deadline nộp AI Spec là khi nào?" --snapshot data\discord_snapshot_sample.json --required-authority official --embedding-provider hashing-test --vector-store memory
```

Chạy bằng OpenAI embedding và in-memory vector index:

```powershell
python -m src.cli "Có thread nào chia sẻ về prompt guardrail không?" --snapshot data\discord_snapshot_sample.json --embedding-provider openai --vector-store memory
```

Chạy bằng OpenAI embedding và Qdrant:

```powershell
python -m src.cli "Có thread nào chia sẻ về prompt guardrail không?" --snapshot data\discord_snapshot_sample.json --embedding-provider openai --vector-store qdrant
```

`--local-embeddings` vẫn còn nhưng chỉ là alias cũ cho `--embedding-provider hashing-test`; không dùng cho demo chất lượng thật.

## Chạy AI Engine

Không dùng LLM, chỉ kiểm tra deterministic RAG/policy:

```powershell
python -m src.engine_cli "Deadline nộp AI Spec là khi nào?" --snapshot data\discord_snapshot_sample.json --embedding-provider hashing-test --vector-store memory
python -m src.engine_cli "Cái bài agent hôm trước đâu?" --snapshot data\discord_snapshot_sample.json --embedding-provider hashing-test --vector-store memory
```

Chạy luồng AI thật bằng OpenAI embedding + OpenAI LLM:

```powershell
python -m src.engine_cli "Deadline nộp AI Spec là khi nào?" --snapshot data\discord_snapshot_sample.json --embedding-provider openai --vector-store auto --use-llm
```

LLM chỉ được gọi sau retrieval/sufficiency gate. Nếu citation verification fail, engine không trả câu tổng hợp mà chuyển sang fallback.

## Discord Sync Connector

Connector Discord hiện chỉ làm nhiệm vụ lấy dữ liệu đã allowlist vào snapshot RAG. Nó không phải answer path và không gọi LLM để đọc Discord trực tiếp.

1. Bật Developer Mode trong Discord, copy Server ID và Channel/Forum Channel ID cần sync.
2. Copy `data/discord_scope.example.json` thành file cấu hình thật, ví dụ `data/discord_scope.local.json`.
3. Sửa các `channel_id`, `course`, `category`, `forum_channel_name` theo server thật.
4. Điền `.env`:

```text
DISCORD_BOT_TOKEN=...
DISCORD_SERVER_ID=...
DISCORD_SYNC_LIMIT=500
```

Chạy sync một hoặc nhiều channel allowlist:

```powershell
python -m src.discord_sync_cli --scope-config data\discord_scope.local.json --output data\discord_snapshot.json
```

Chỉ sync một channel cụ thể:

```powershell
python -m src.discord_sync_cli --scope-config data\discord_scope.local.json --output data\discord_snapshot.json --channel-id <DISCORD_CHANNEL_ID>
```

Sau khi sync, kiểm tra luồng RAG trên snapshot mới:

```powershell
python -m src.engine_cli "Link nộp lab ở đâu?" --snapshot data\discord_snapshot.json --embedding-provider openai --vector-store auto --use-llm
```

## Chạy Golden Set

```powershell
python -m src.eval_runner --golden ..\eval\golden_set.csv --output - --snapshot data\discord_snapshot_sample.json --embedding-provider hashing-test --vector-store memory
```

Có thể thêm `--use-llm` và đổi `--embedding-provider openai` để chạy evaluation bằng luồng gần production hơn.

## Chạy Test

```powershell
python -m unittest discover -s tests
```

## CP4 Direction - API Và Fresh-Index RAG

Sau CP3, hướng triển khai tiếp theo là Fresh-Index RAG:

- `Freshness layer`: sync dữ liệu từ channel/thread đã allowlist bằng snapshot, manual `Sync now`, scheduled sync hoặc Gateway event nếu kịp.
- `RAG layer`: dữ liệu đã sync được normalize, chunk, embedding và upsert vào Qdrant. Đây là đường trả lời duy nhất.

Điều hướng mặc định:

- `Auto`: engine tự phân loại câu hỏi và route.
- `Official`: chỉ dùng thông báo chính thức, phù hợp deadline/link Zoom/lịch/cách nộp/quy định.
- `Sharing`: chỉ dùng thread chia sẻ, phù hợp câu hỏi dạng "có bài nào nói về..." hoặc cần gợi ý tài nguyên.
- `Selected channel`: user chọn channel cụ thể, nhưng backend chỉ chấp nhận channel trong allowlist/admin-approved.

Giá trị của RAG nằm rõ nhất ở `Sharing`: user có thể hỏi bằng nhu cầu mơ hồ hoặc keyword không trùng tiêu đề thread, engine vẫn semantic retrieve và đề xuất các thread liên quan. Với `Announcement`, freshness đến từ sync thường xuyên hoặc nút update trước khi hỏi. Nguồn mới vẫn phải được normalize/chunk/index/retrieve/verify trước khi answer.

API dự kiến:

- `POST /api/chat`: hỏi đáp chính cho UI/Discord bot.
- `POST /api/retrieve`: debug retrieval/ranking.
- `POST /api/sync/channel/{channel_id}`: sync một channel đã approve.
- `POST /api/sync/thread/{thread_id}`: sync một thread cụ thể.
- `POST /api/sync/selected-scope`: sync theo scope UI đang chọn.
- `POST /api/sync/course/{course}`: sync các channel allowlist của một khóa.
- `GET /api/discord/channels`: liệt kê channel bot thấy được sau khi lọc allowlist.

Request `/api/chat` dự kiến nhận thêm scope:

```json
{
  "question": "Workshop hôm nay có link Zoom chưa?",
  "mode": "auto",
  "scope": {
    "course": "K4",
    "category": "ly_thuyet",
    "room": "D302",
    "channel_ids": []
  }
}
```

Sync policy:

- `thong-bao-chung`: manual `Sync now` + scheduled sync 1-3 phút/lần khi demo hoặc trước phiên học.
- `ly-thuyet` / `Lec-D302`: scheduled sync 3-5 phút/lần.
- `thuc-hanh-lab` / `Lab-D305`: scheduled sync 3-5 phút/lần.
- `chia-se` / `venture-arena`: scheduled sync 10-15 phút/lần.
- archived threads: reconciliation 6-24 giờ/lần.

Discord connector nên có các thao tác tối thiểu: list allowed channels, fetch recent messages, list forum threads, fetch một thread cụ thể và sync selected scope. Không phụ thuộc vào Discord message search theo keyword; search thật nằm ở BM25 + embedding + Qdrant của hệ thống.

## Ghi Chú Deploy

- API deploy chỉ cần set env trên server: `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_EMBEDDING_MODEL`.
- Nếu dùng Qdrant Cloud, thêm `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION`.
- Không commit `.env` thật hoặc dữ liệu Discord nhạy cảm.
- Snapshot MVP chỉ nên chứa post/thread được phép dùng và đã redact nếu cần.
