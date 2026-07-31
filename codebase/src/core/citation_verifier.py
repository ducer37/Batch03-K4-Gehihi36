from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .schemas import RetrievedChunk


DATE_TIME_RE = re.compile(
    r"\b(?:\d{1,2}[:h]\d{2}|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{1,2}\s*giờ|\d{1,2}h|\d{1,2}:\d{2})\b",
    flags=re.IGNORECASE | re.UNICODE,
)


@dataclass(slots=True)
class VerificationResult:
    valid: bool
    reason_code: str | None = None
    verified_urls: list[str] = field(default_factory=list)
    verified_dates: list[str] = field(default_factory=list)


def verify_citations(
    answer_payload: dict[str, Any],
    retrieved_chunks: list[RetrievedChunk],
    *,
    requires_official_date: bool = False,
) -> VerificationResult:
    retrieved_by_chunk_id = {item.chunk.chunk_id: item.chunk for item in retrieved_chunks}
    retrieved_by_source_id = {item.chunk.source_id: item.chunk for item in retrieved_chunks}
    citations = answer_payload.get("citations") or []
    if answer_payload.get("answer") and not citations:
        return VerificationResult(valid=False, reason_code="CITATION_VERIFICATION_FAILED")

    for citation in citations:
        chunk_id = citation.get("chunk_id")
        source_id = citation.get("source_id")
        chunk = retrieved_by_chunk_id.get(chunk_id) if chunk_id else retrieved_by_source_id.get(source_id)
        if chunk is None:
            return VerificationResult(valid=False, reason_code="CITATION_VERIFICATION_FAILED")

        for url in citation.get("external_urls") or []:
            if url not in chunk.external_urls:
                return VerificationResult(valid=False, reason_code="CITATION_VERIFICATION_FAILED")

        deep_link = citation.get("discord_deep_link")
        if deep_link and deep_link != chunk.discord_deep_link:
            return VerificationResult(valid=False, reason_code="CITATION_VERIFICATION_FAILED")

    verified_urls = _verify_urls(answer_payload, retrieved_chunks)
    if verified_urls is None:
        return VerificationResult(valid=False, reason_code="CITATION_VERIFICATION_FAILED")

    verified_dates = _verify_dates(answer_payload, retrieved_chunks, requires_official_date=requires_official_date)
    if verified_dates is None:
        return VerificationResult(valid=False, reason_code="CITATION_VERIFICATION_FAILED")

    return VerificationResult(valid=True, verified_urls=verified_urls, verified_dates=verified_dates)


def _verify_urls(answer_payload: dict[str, Any], retrieved_chunks: list[RetrievedChunk]) -> list[str] | None:
    answer_text = answer_payload.get("answer") or ""
    urls = re.findall(r"https?://\S+", answer_text)
    source_urls = {url for item in retrieved_chunks for url in item.chunk.external_urls}
    verified: list[str] = []
    for url in urls:
        clean_url = url.rstrip(").,;]}>")
        if clean_url not in source_urls:
            return None
        verified.append(clean_url)
    return verified


def _verify_dates(
    answer_payload: dict[str, Any],
    retrieved_chunks: list[RetrievedChunk],
    *,
    requires_official_date: bool,
) -> list[str] | None:
    answer_text = answer_payload.get("answer") or ""
    dates = DATE_TIME_RE.findall(answer_text)
    if not dates:
        return []

    searchable_chunks = [item.chunk for item in retrieved_chunks if not requires_official_date or item.chunk.authority == "official"]
    source_text = "\n".join(chunk.display_text for chunk in searchable_chunks)
    verified: list[str] = []
    for date in dates:
        if date not in source_text:
            return None
        verified.append(date)
    return verified
