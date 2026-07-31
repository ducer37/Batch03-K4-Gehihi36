from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class QdrantRequestError(RuntimeError):
    def __init__(self, method: str, path: str, detail: str, *, status_code: int | None = None) -> None:
        self.method = method
        self.path = path
        self.detail = detail
        self.status_code = status_code
        status = f"HTTP {status_code}: " if status_code is not None else ""
        super().__init__(f"Qdrant request failed: {method} {path}: {status}{detail}")


@dataclass(slots=True)
class QdrantHttpClient:
    url: str
    api_key: str | None = None
    timeout_seconds: int = 45

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.url.rstrip('/')}{path}",
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            headers=self._headers(),
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8")
            except OSError:
                detail = str(exc)
            raise QdrantRequestError(method, path, detail, status_code=exc.code) from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise QdrantRequestError(method, path, str(exc)) from exc

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["api-key"] = self.api_key
        return headers

