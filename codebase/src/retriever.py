"""
retriever.py — Hybrid Retriever (Keyword + Semantic + RRF Rerank)
Discord Knowledge Finder — Nhóm Gehihi36

Flow:
    query → keyword_search (BM25) + semantic_search (SBERT cosine)
         → merge_rrf (Reciprocal Rank Fusion)
         → official source bonus
         → top 3-5 kết quả kèm score
"""

import math
from typing import Optional
from ingest import IngestPipeline, tokenize_vi

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

# ---------------------------------------------------------------------------
# Hằng số
# ---------------------------------------------------------------------------
RRF_K = 60          # hằng số RRF (chuẩn Cormack et al. 2009)
OFFICIAL_BONUS = 0.1  # điểm cộng thêm cho source_type == "official"
DEFAULT_TOP_K = 5


# ============================================================
# Keyword Search — BM25 với Pure-Python Fallback
# ============================================================

def keyword_search(
    query: str,
    bm25,
    chunks: list[dict],
    top_k: int = 10,
) -> list[tuple[dict, float]]:
    """
    Tìm kiếm keyword bằng BM25 (hoặc word overlap fallback nếu không có BM25).
    Trả về list[(chunk, score)] đã sort theo score giảm dần.
    """
    tokenized_query = tokenize_vi(query)
    if not tokenized_query:
        return []

    if bm25 is not None:
        scores = bm25.get_scores(tokenized_query)
        indexed = [(chunks[i], float(scores[i])) for i in range(len(chunks))]
        indexed = [(c, s) for c, s in indexed if s > 0]
    else:
        # Fallback pure-Python word overlap & term frequency score
        query_set = set(tokenized_query)
        indexed = []
        for chunk in chunks:
            chunk_tokens = tokenize_vi(chunk["full_text"])
            if not chunk_tokens:
                continue
            # Đếm số từ trùng khớp
            match_count = sum(1 for t in chunk_tokens if t in query_set)
            if match_count > 0:
                score = match_count / math.sqrt(len(chunk_tokens))
                indexed.append((chunk, score))

    indexed.sort(key=lambda x: x[1], reverse=True)
    return indexed[:top_k]


# ============================================================
# Semantic Search — Cosine Similarity với Fallback
# ============================================================

def semantic_search(
    query: str,
    sbert_model,
    embeddings,
    chunks: list[dict],
    top_k: int = 10,
) -> list[tuple[dict, float]]:
    """
    Tìm kiếm semantic bằng cosine similarity giữa query embedding và chunk embeddings.
    """
    if sbert_model is None or embeddings is None or not NUMPY_AVAILABLE:
        return []

    query_emb = sbert_model.encode([query], convert_to_numpy=True)  # shape (1, D)

    # Cosine similarity
    query_norm = query_emb / (np.linalg.norm(query_emb, axis=1, keepdims=True) + 1e-10)
    corpus_norm = embeddings / (np.linalg.norm(embeddings, axis=1, keepdims=True) + 1e-10)
    sims = (query_norm @ corpus_norm.T)[0]  # shape (N,)

    indexed = [(chunks[i], float(sims[i])) for i in range(len(chunks))]
    indexed.sort(key=lambda x: x[1], reverse=True)
    return indexed[:top_k]


# ============================================================
# Merge & Rerank — Reciprocal Rank Fusion (RRF)
# ============================================================

def rrf_score(rank: int, k: int = RRF_K) -> float:
    """
    Điểm RRF của một kết quả tại vị trí rank (1-indexed).
    RRF(r) = 1 / (k + r)
    Không cần normalize score khác đơn vị, nên phù hợp để merge BM25 và cosine.
    """
    return 1.0 / (k + rank)


def merge_and_rerank(
    keyword_results: list[tuple[dict, float]],
    semantic_results: list[tuple[dict, float]],
    top_k: int = DEFAULT_TOP_K,
) -> list[dict]:
    """
    Merge kết quả từ keyword search và semantic search bằng RRF.
    Cộng thêm OFFICIAL_BONUS cho source_type == 'official'.
    Trả về top_k chunks đã có field 'score' và 'rank'.
    """
    rrf_scores: dict[str, float] = {}  # citation_id → tổng điểm RRF
    chunk_map: dict[str, dict] = {}    # citation_id → chunk object

    # Tính RRF từ keyword results
    for rank, (chunk, _raw_score) in enumerate(keyword_results, start=1):
        cid = chunk["citation_id"]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + rrf_score(rank)
        chunk_map[cid] = chunk

    # Tính RRF từ semantic results
    for rank, (chunk, _raw_score) in enumerate(semantic_results, start=1):
        cid = chunk["citation_id"]
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + rrf_score(rank)
        chunk_map[cid] = chunk

    # Cộng bonus cho official source (theo spec §5: ưu tiên Thông Báo)
    for cid, chunk in chunk_map.items():
        if chunk.get("source_type") == "official":
            rrf_scores[cid] += OFFICIAL_BONUS

    # Sort và lấy top_k
    sorted_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)
    top_ids = sorted_ids[:top_k]

    results = []
    for rank, cid in enumerate(top_ids, start=1):
        chunk = chunk_map[cid].copy()
        chunk["score"] = round(rrf_scores[cid], 4)
        chunk["rank"] = rank
        results.append(chunk)

    return results


# ============================================================
# Fallback: chỉ keyword (nếu SBERT không available)
# ============================================================

def keyword_only_rerank(
    keyword_results: list[tuple[dict, float]],
    top_k: int = DEFAULT_TOP_K,
) -> list[dict]:
    """Fallback khi semantic search không available: chỉ dùng BM25."""
    results = []
    # Normalize BM25 score sang [0, 1]
    if not keyword_results:
        return []
    max_score = max(s for _, s in keyword_results)
    for rank, (chunk, score) in enumerate(keyword_results[:top_k], start=1):
        c = chunk.copy()
        normalized = score / max_score if max_score > 0 else 0
        if c.get("source_type") == "official":
            normalized += OFFICIAL_BONUS
        c["score"] = round(normalized, 4)
        c["rank"] = rank
        results.append(c)
    return results


# ============================================================
# PUBLIC API: Retriever class
# ============================================================

class Retriever:
    """
    Retriever chính cho Discord Knowledge Finder.

    Sử dụng:
        pipeline = IngestPipeline("codebase/data/discord_snapshot_sample.json").run()
        retriever = Retriever(pipeline)
        results = retriever.search("deadline nộp AI Spec là khi nào?")
    """

    def __init__(self, pipeline: IngestPipeline):
        self.chunks = pipeline.chunks
        self.bm25 = pipeline.bm25
        self.sbert_model = pipeline.sbert_model_obj
        self.embeddings = pipeline.embeddings
        self._has_semantic = self.sbert_model is not None and self.embeddings is not None

    def search(self, query: str, top_k: int = DEFAULT_TOP_K) -> list[dict]:
        """
        Tìm kiếm hybrid và trả về top_k kết quả.

        Mỗi kết quả có:
            - citation_id, parent_source_id
            - channel, source_type, title, url, created_at, tags
            - content_snippet (150 ký tự đầu của content gốc)
            - score (float, cao hơn = liên quan hơn)
            - rank (1 = liên quan nhất)
        """
        # Keyword search
        kw_results = keyword_search(query, self.bm25, self.chunks, top_k=10)

        # Semantic search
        if self._has_semantic:
            sem_results = semantic_search(
                query, self.sbert_model, self.embeddings, self.chunks, top_k=10
            )
            merged = merge_and_rerank(kw_results, sem_results, top_k=top_k)
        else:
            merged = keyword_only_rerank(kw_results, top_k=top_k)

        return merged

    def format_for_display(self, results: list[dict]) -> str:
        """Tạo chuỗi hiển thị kết quả (dùng cho CLI hoặc UI đơn giản)."""
        if not results:
            return "Không tìm thấy nguồn liên quan."
        lines = []
        for r in results:
            badge = "🔵 Official" if r["source_type"] == "official" else "🟢 Community"
            lines.append(
                f"[{r['rank']}] ({badge}) {r['title']}\n"
                f"    Citation: {r['citation_id']} | Score: {r['score']}\n"
                f"    {r['content_snippet'][:150]}...\n"
                f"    🔗 {r['url']}\n"
            )
        return "\n".join(lines)


# ============================================================
# CLI: chạy thẳng để test
# ============================================================

if __name__ == "__main__":
    import sys

    snapshot = "codebase/data/discord_snapshot_sample.json"
    query = sys.argv[1] if len(sys.argv) > 1 else "deadline nộp AI Spec là khi nào?"

    print(f"[RETRIEVER] Query: '{query}'")
    print("[RETRIEVER] Đang ingest pipeline...")

    pipeline = IngestPipeline(snapshot).run()
    retriever = Retriever(pipeline)

    print(f"\n[RETRIEVER] Searching top {DEFAULT_TOP_K}...")
    results = retriever.search(query)

    print("\n=== KẾT QUẢ ===")
    print(retriever.format_for_display(results))

    # In JSON để debug
    import json
    print("\n=== JSON ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))
