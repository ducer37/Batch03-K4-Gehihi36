from __future__ import annotations

import json
from typing import Any

from ..core.schemas import QueryAnalysis, RetrievedChunk


SYSTEM_PROMPT = """Bạn là AI Engine của Discord Knowledge Finder.

Luật bắt buộc:
- Chỉ dùng các nguồn được cung cấp trong retrieved_chunks.
- Không tự tạo URL, deadline, ngày giờ, source_id hoặc citation.
- Mỗi claim quan trọng phải có [source: chunk_id] trong answer.
- Deadline/quy định/cách nộp chỉ được xác nhận từ nguồn official.
- Nguồn community chỉ dùng để gợi ý thread/chia sẻ, không dùng để chốt thông tin chính thức.
- Khi query tìm thread Chia sẻ, hãy nhóm theo bài/thread; không liệt kê nhiều chunk của cùng một thread như nhiều bài khác nhau.
- Nếu nguồn không đủ căn cứ, trả lời ngắn rằng không đủ căn cứ.

Chỉ trả về JSON hợp lệ theo schema:
{
  "answer": "string",
  "citations": [
    {
      "source_id": "string",
      "chunk_id": "string",
      "chunk_kind": "string",
      "authority": "official|community",
      "title": "string",
      "discord_deep_link": "string|null",
      "external_urls": ["string"]
    }
  ]
}
"""


def build_grounded_messages(analysis: QueryAnalysis, chunks: list[RetrievedChunk]) -> list[dict[str, str]]:
    payload = {
        "query_analysis": analysis.to_dict(),
        "retrieved_chunks": [_chunk_payload(item) for item in chunks],
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Hãy tạo câu trả lời grounded cho query sau:\n"
            + json.dumps(payload, ensure_ascii=False, indent=2),
        },
    ]


def _chunk_payload(item: RetrievedChunk) -> dict[str, Any]:
    chunk = item.chunk
    return {
        "source_id": chunk.source_id,
        "chunk_id": chunk.chunk_id,
        "chunk_kind": chunk.chunk_kind,
        "authority": chunk.authority,
        "title": chunk.title,
        "display_text": chunk.display_text,
        "external_urls": chunk.external_urls,
        "discord_deep_link": chunk.discord_deep_link,
        "score": item.score,
    }
