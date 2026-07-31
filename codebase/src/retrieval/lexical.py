from __future__ import annotations

import math
from collections import Counter, defaultdict

from ..core.schemas import Chunk
from ..core.text_utils import tokenize


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.doc_tokens = [tokenize(_searchable_text(chunk)) for chunk in chunks]
        self.doc_lengths = [len(tokens) for tokens in self.doc_tokens]
        self.avgdl = sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0.0
        self.term_freqs = [Counter(tokens) for tokens in self.doc_tokens]
        self.doc_freqs: dict[str, int] = defaultdict(int)
        for tokens in self.doc_tokens:
            for token in set(tokens):
                self.doc_freqs[token] += 1

    def search(self, query: str, top_k: int = 20, candidates: list[int] | None = None) -> list[tuple[int, float]]:
        query_tokens = tokenize(query)
        if not query_tokens or not self.chunks:
            return []
        candidate_indices = candidates if candidates is not None else list(range(len(self.chunks)))
        scored = [(index, self._score(index, query_tokens)) for index in candidate_indices]
        scored = [(index, score) for index, score in scored if score > 0]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def _score(self, index: int, query_tokens: list[str]) -> float:
        score = 0.0
        doc_len = self.doc_lengths[index]
        term_freq = self.term_freqs[index]
        total_docs = len(self.chunks)
        for token in query_tokens:
            if token not in term_freq:
                continue
            df = self.doc_freqs.get(token, 0)
            idf = math.log(1 + (total_docs - df + 0.5) / (df + 0.5))
            freq = term_freq[token]
            denominator = freq + self.k1 * (1 - self.b + self.b * doc_len / (self.avgdl or 1))
            score += idf * (freq * (self.k1 + 1)) / denominator
        return score


def _searchable_text(chunk: Chunk) -> str:
    return f"{chunk.title}\n{chunk.display_text}\n{' '.join(chunk.external_urls)}"
