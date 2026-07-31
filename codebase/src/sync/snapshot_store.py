from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class SnapshotStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError(f"Snapshot must be a JSON array: {self.path}")
        return data

    def save(self, records: list[dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def upsert(self, new_records: list[dict[str, Any]], *, key: str = "source_id") -> tuple[list[dict[str, Any]], int, int]:
        records = self.load()
        positions = {str(record.get(key)): index for index, record in enumerate(records) if record.get(key)}
        inserted = 0
        updated = 0
        for record in new_records:
            record_key = str(record.get(key) or "")
            if not record_key:
                continue
            if record_key in positions:
                records[positions[record_key]] = record
                updated += 1
            else:
                positions[record_key] = len(records)
                records.append(record)
                inserted += 1
        records.sort(key=lambda item: (str(item.get("created_at") or ""), str(item.get("source_id") or "")))
        self.save(records)
        return records, inserted, updated

