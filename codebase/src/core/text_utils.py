from __future__ import annotations

import re
import unicodedata


URL_RE = re.compile(r"https?://[^\s<>()\[\]]+", flags=re.UNICODE)
TOKEN_RE = re.compile(r"https?://\S+|[\wÀ-ỹ]+(?:[-_.][\wÀ-ỹ]+)*", flags=re.UNICODE)


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).lower()
    return TOKEN_RE.findall(normalized)


def extract_urls(text: str) -> list[str]:
    urls = URL_RE.findall(text or "")
    return [url.rstrip(").,;]}>") for url in urls]


def token_count(text: str) -> int:
    return len(tokenize(text))


def split_semantic_units(text: str) -> list[str]:
    text = normalize_text(text)
    if not text:
        return []

    units: list[str] = []
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    for paragraph in paragraphs:
        lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
        if len(lines) > 1 and any(line.startswith(("-", "*", "•")) or re.match(r"^\d+[.)]\s+", line) for line in lines):
            units.extend(lines)
        else:
            units.append(paragraph)
    return units


def pack_units(units: list[str], target_min: int = 250, target_max: int = 350, overlap_tokens: int = 40) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0

    for unit in units:
        unit_tokens = token_count(unit)
        if current and current_tokens + unit_tokens > target_max:
            chunks.append("\n".join(current).strip())
            current = _tail_overlap(current, overlap_tokens)
            current_tokens = token_count("\n".join(current))
        current.append(unit)
        current_tokens += unit_tokens

        if current_tokens >= target_min:
            chunks.append("\n".join(current).strip())
            current = _tail_overlap(current, overlap_tokens)
            current_tokens = token_count("\n".join(current))

    if current:
        text = "\n".join(current).strip()
        if text and (not chunks or text != chunks[-1]):
            chunks.append(text)
    return chunks


def _tail_overlap(units: list[str], overlap_tokens: int) -> list[str]:
    if overlap_tokens <= 0:
        return []
    kept: list[str] = []
    total = 0
    for unit in reversed(units):
        unit_tokens = token_count(unit)
        if kept and total + unit_tokens > overlap_tokens:
            break
        kept.insert(0, unit)
        total += unit_tokens
    return kept
