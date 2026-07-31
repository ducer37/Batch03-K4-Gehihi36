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

## Chạy Golden Set

```powershell
python -m src.eval_runner --golden ..\eval\golden_set.csv --output - --snapshot data\discord_snapshot_sample.json --embedding-provider hashing-test --vector-store memory
```

Có thể thêm `--use-llm` và đổi `--embedding-provider openai` để chạy evaluation bằng luồng gần production hơn.

## Chạy Test

```powershell
python -m unittest discover -s tests
```

## Ghi Chú Deploy

- API deploy chỉ cần set env trên server: `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_EMBEDDING_MODEL`.
- Nếu dùng Qdrant Cloud, thêm `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION`.
- Không commit `.env` thật hoặc dữ liệu Discord nhạy cảm.
- Snapshot MVP chỉ nên chứa post/thread được phép dùng và đã redact nếu cần.
