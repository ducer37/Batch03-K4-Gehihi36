from __future__ import annotations

import argparse
import json
import os
import sys

from .core.env import load_dotenv_if_available
from .retrieval.qdrant_http import QdrantHttpClient, QdrantRequestError


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv_if_available()

    parser = argparse.ArgumentParser(description="Small Qdrant admin helper for local demo/reset.")
    parser.add_argument("action", choices=["delete-collection", "collection-info", "point-info"])
    parser.add_argument("--collection", default=os.getenv("QDRANT_COLLECTION", "discord_knowledge_chunks"))
    parser.add_argument("--point-id", type=int, default=1)
    args = parser.parse_args()

    url = os.getenv("QDRANT_URL")
    if not url:
        raise SystemExit("QDRANT_URL is required.")
    client = QdrantAdminClient(url.rstrip("/"), os.getenv("QDRANT_API_KEY"))

    if args.action == "delete-collection":
        result = client.delete_collection(args.collection)
    elif args.action == "collection-info":
        result = client.collection_info(args.collection)
    else:
        result = client.point_info(args.collection, args.point_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))


class QdrantAdminClient:
    def __init__(self, url: str, api_key: str | None, timeout_seconds: int = 45) -> None:
        self.http = QdrantHttpClient(url, api_key, timeout_seconds)

    def delete_collection(self, collection: str) -> dict:
        try:
            data = self._request("DELETE", f"/collections/{collection}")
            return {"collection": collection, "deleted": True, "response": data}
        except QdrantRequestError as exc:
            if exc.status_code == 404:
                return {"collection": collection, "deleted": False, "reason": "already_missing"}
            raise

    def collection_info(self, collection: str) -> dict:
        try:
            return self._request("GET", f"/collections/{collection}")
        except QdrantRequestError as exc:
            if exc.status_code == 404:
                return {"collection": collection, "exists": False}
            raise

    def point_info(self, collection: str, point_id: int) -> dict:
        try:
            return self._request(
                "POST",
                f"/collections/{collection}/points",
                {"ids": [point_id], "with_payload": True, "with_vector": False},
            )
        except QdrantRequestError as exc:
            if exc.status_code == 404:
                return {"collection": collection, "point_id": point_id, "exists": False}
            raise

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        return self.http.request(method, path, body)


if __name__ == "__main__":
    main()
