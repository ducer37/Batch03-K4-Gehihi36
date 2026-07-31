# Reflection - Lê Trọng Việt Dũng

Mã HV: 2A202601746

## Vai trò

Tools, Data Pipeline, Discord Sync Connector.

## Phần mình làm

Mình chịu trách nhiệm toàn bộ data layer: build `ingestion/` (loader và chunker), `retrieval/` (BM25 lexical, OpenAI embedding adapter, Qdrant store, hybrid retrieval với RRF), và `sync/` (Discord connector, snapshot store). Mình crawl Discord snapshot thật từ các channel whitelist của khóa, normalize thành format `SourceDocument` và `Chunk` theo schema trong `core/schemas.py`, rồi index vào Qdrant. Mình cũng build `discord_sync_cli.py` để nhóm có thể sync data mới mà không cần sửa code. Ngoài ra mình đảm nhận mining Discord data cho `evidence/mining_log.md` và setup `data/discord_scope.local.json` registry.

## AI đã hỗ trợ mình thế nào

AI hỗ trợ mình thiết kế chunking strategy — mình đưa vài ví dụ message Discord dài và hỏi "nên chunk thế nào để không cắt đứt URL khỏi câu mô tả?". AI gợi ý giữ URL gắn với câu chứa nó, và dùng semantic unit boundary thay vì fixed-size split. Mình implement `split_semantic_units()` và `pack_units()` trong `text_utils.py` dựa theo gợi ý đó. AI cũng giúp mình debug Qdrant upsert khi chunk quá lớn vượt payload limit.

## Một case fail của nhóm và mình học được gì

Lần đầu build snapshot, mình không normalize `discord_deep_link` đúng format, dẫn đến citation verification fail cho mọi case có deep link. Vì `guild_id` bị lowercase trong một số message nhưng uppercase trong config, so sánh string fail. Bài học: normalize mọi ID về cùng format (lowercase) ngay từ ingestion stage, đừng để downstream verify. Sau khi fix, citation verification pass 100%.

## Nếu làm tiếp, mình sẽ sửa gì trước

Build incremental sync thật sự: hiện tại mỗi lần sync vẫn upsert lại toàn bộ nếu `content_hash` thay đổi, nhưng chưa có cơ chế xóa vector cũ của source đã bị delete trên Discord. Cần thêm delete-by-source-id khi sync phát hiện message bị remove.
