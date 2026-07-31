"""
ingest.py — Data Ingestion Pipeline
Discord Knowledge Finder — Nhóm Gehihi36

Pipeline:
    load_snapshot → clean_text → chunk_if_long → assign_citation_id
    → build_keyword_index (BM25) → build_semantic_index (SentenceTransformer)
"""

import json
import re
import math
from pathlib import Path
from typing import Optional

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("[WARN] numpy chưa được cài. Sẽ sử dụng pure-Python math fallback.")

try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
except ImportError:
    BM25_AVAILABLE = False
    print("[WARN] rank-bm25 chưa được cài. Keyword search sẽ dùng pure-Python TF-IDF/overlap fallback.")

try:
    from sentence_transformers import SentenceTransformer
    SBERT_AVAILABLE = True
except ImportError:
    SBERT_AVAILABLE = False
    print("[WARN] sentence-transformers chưa được cài. Semantic search sẽ dùng fallback.")

# ============================================================
# BƯỚC 1: Load snapshot
# ============================================================

def load_snapshot(json_path: str) -> list[dict]:
    """Load danh sách post/thread từ file JSON snapshot."""
    path = Path(json_path)
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy snapshot: {json_path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    print(f"[INGEST] Loaded {len(data)} entries từ {json_path}")
    return data


# ============================================================
# BƯỚC 2: Clean text
# ============================================================

def clean_text(text: str) -> str:
    """
    Làm sạch text:
    - Chuẩn hóa whitespace (nhiều space/newline → 1 space)
    - Xóa ký tự điều khiển
    - Giữ nguyên dấu tiếng Việt
    """
    if not text:
        return ""
    # Xóa ký tự điều khiển (trừ newline và tab)
    text = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]", "", text)
    # Chuẩn hóa nhiều newline → một newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Chuẩn hóa nhiều space → một space
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def build_full_text(entry: dict) -> str:
    """
    Ghép title + content + tất cả comments thành một chuỗi full_text để index.
    Format: [TITLE] title | [CONTENT] content | [COMMENT] comment1 | [COMMENT] comment2
    """
    parts = []
    if entry.get("title"):
        parts.append(f"[TITLE] {clean_text(entry['title'])}")
    if entry.get("content"):
        parts.append(f"[CONTENT] {clean_text(entry['content'])}")
    for comment in entry.get("comments", []):
        if comment.get("content"):
            parts.append(f"[COMMENT] {clean_text(comment['content'])}")
    return " | ".join(parts)


# ============================================================
# BƯỚC 3: Chunk nếu dài
# ============================================================

CHUNK_MAX_CHARS = 500  # ngưỡng chunk


def chunk_text(text: str, max_chars: int = CHUNK_MAX_CHARS) -> list[str]:
    """
    Split text thành các chunks ≤ max_chars ký tự.
    Ưu tiên split theo dấu chấm/xuống dòng để không cắt giữa câu.
    """
    if len(text) <= max_chars:
        return [text]

    chunks = []
    # Split theo câu/đoạn trước
    sentences = re.split(r"(?<=[.!?\n])\s+", text)
    current_chunk = ""
    for sentence in sentences:
        if len(current_chunk) + len(sentence) + 1 <= max_chars:
            current_chunk = (current_chunk + " " + sentence).strip()
        else:
            if current_chunk:
                chunks.append(current_chunk)
            # Nếu câu đơn dài hơn max_chars, force split
            if len(sentence) > max_chars:
                for i in range(0, len(sentence), max_chars):
                    chunks.append(sentence[i:i + max_chars])
                current_chunk = ""
            else:
                current_chunk = sentence
    if current_chunk:
        chunks.append(current_chunk)
    return chunks if chunks else [text]


# ============================================================
# BƯỚC 4: Gắn citation_id + tạo chunks
# ============================================================

def process_entries(entries: list[dict]) -> list[dict]:
    """
    Xử lý toàn bộ entries: clean → chunk → gắn citation_id.
    Trả về danh sách chunks (mỗi chunk là 1 unit để index và retrieve).
    """
    chunks = []
    for entry in entries:
        source_id = entry["source_id"]
        full_text = build_full_text(entry)
        text_chunks = chunk_text(full_text)

        for i, chunk_text_content in enumerate(text_chunks):
            citation_id = source_id if len(text_chunks) == 1 else f"{source_id}-chunk{i}"
            chunk = {
                # Fields để retrieve/cite
                "citation_id": citation_id,
                "parent_source_id": source_id,
                "chunk_index": i,
                "total_chunks": len(text_chunks),
                # Metadata để filter và display
                "channel": entry.get("channel", ""),
                "source_type": entry.get("source_type", "community"),
                "title": entry.get("title", ""),
                "url": entry.get("url", ""),
                "created_at": entry.get("created_at", ""),
                "tags": entry.get("tags", []),
                # Text để index
                "full_text": chunk_text_content,
                # Snippet để hiện trong kết quả (150 ký tự đầu của content gốc)
                "content_snippet": clean_text(entry.get("content", ""))[:200],
            }
            chunks.append(chunk)

    print(f"[INGEST] Tạo được {len(chunks)} chunks từ {len(entries)} entries")
    return chunks


# ============================================================
# BƯỚC 5a: Build keyword index (BM25)
# ============================================================

def tokenize_vi(text: str) -> list[str]:
    """
    Tokenize đơn giản cho tiếng Việt:
    - Split theo space và dấu câu
    - Lowercase
    - Giữ dấu tiếng Việt (KHÔNG strip dấu)
    """
    text = text.lower()
    tokens = re.split(r"[\s\|\[\],.!?;:\"'()/\-_]+", text)
    return [t for t in tokens if len(t) > 1]


def build_keyword_index(chunks: list[dict]):
    """
    Xây BM25 index từ danh sách chunks.
    Trả về (bm25_model, tokenized_corpus) hoặc None nếu BM25 chưa được cài.
    """
    if not BM25_AVAILABLE:
        print("[WARN] BM25 không available. Keyword search bị tắt.")
        return None, None

    corpus = [tokenize_vi(chunk["full_text"]) for chunk in chunks]
    bm25 = BM25Okapi(corpus)
    print(f"[INGEST] BM25 index built: {len(corpus)} documents")
    return bm25, corpus


# ============================================================
# BƯỚC 5b: Build semantic index (Sentence Transformers)
# ============================================================

SBERT_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"


def build_semantic_index(chunks: list[dict], model_name: str = SBERT_MODEL_NAME):
    """
    Encode tất cả chunks thành embeddings bằng SentenceTransformer.
    Trả về (model, embeddings_array) hoặc (None, None) nếu SBERT chưa cài.
    """
    if not SBERT_AVAILABLE:
        print("[WARN] sentence-transformers không available. Semantic search bị tắt.")
        return None, None

    print(f"[INGEST] Loading model '{model_name}'...")
    model = SentenceTransformer(model_name)
    texts = [chunk["full_text"] for chunk in chunks]
    print(f"[INGEST] Encoding {len(texts)} chunks...")
    embeddings = model.encode(texts, show_progress_bar=True, convert_to_numpy=True)
    print(f"[INGEST] Semantic index built: shape={embeddings.shape}")
    return model, embeddings


# ============================================================
# PUBLIC API: IngestPipeline class
# ============================================================

class IngestPipeline:
    """
    Pipeline chính để ingest Discord snapshot.

    Sử dụng:
        pipeline = IngestPipeline("codebase/data/discord_snapshot_sample.json")
        pipeline.run()
        # sau đó truyền pipeline vào Retriever
    """

    def __init__(self, snapshot_path: str, sbert_model: str = SBERT_MODEL_NAME):
        self.snapshot_path = snapshot_path
        self.sbert_model = sbert_model

        # Outputs sau khi run()
        self.chunks: list[dict] = []
        self.bm25 = None
        self.bm25_corpus = None
        self.sbert_model_obj = None
        self.embeddings = None

    def run(self):
        """Chạy toàn bộ pipeline."""
        # 1. Load
        entries = load_snapshot(self.snapshot_path)
        # 2-4. Clean + chunk + assign citation_id
        self.chunks = process_entries(entries)
        # 5a. Keyword index
        self.bm25, self.bm25_corpus = build_keyword_index(self.chunks)
        # 5b. Semantic index
        self.sbert_model_obj, self.embeddings = build_semantic_index(
            self.chunks, self.sbert_model
        )
        print("[INGEST] Pipeline hoàn thành.")
        return self

    def summary(self) -> dict:
        return {
            "total_source_entries": len(set(c["parent_source_id"] for c in self.chunks)),
            "total_chunks": len(self.chunks),
            "bm25_ready": self.bm25 is not None,
            "semantic_ready": self.embeddings is not None,
            "chunk_ids": [c["citation_id"] for c in self.chunks],
        }


# ============================================================
# CLI: chạy thẳng để test
# ============================================================

if __name__ == "__main__":
    import sys

    snapshot = sys.argv[1] if len(sys.argv) > 1 else "codebase/data/discord_snapshot_sample.json"
    pipeline = IngestPipeline(snapshot)
    pipeline.run()
    summary = pipeline.summary()
    print("\n=== INGEST SUMMARY ===")
    for k, v in summary.items():
        if k != "chunk_ids":
            print(f"  {k}: {v}")
    print(f"  chunk_ids: {summary['chunk_ids']}")
