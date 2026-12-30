"""Optional MongoDB Atlas persistence; app remains fully usable without it."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class MongoMemoryStore:
    def __init__(self, uri: str, database: str = "repopilot", collection: str = "user_memory"):
        self.uri = uri.strip()
        self.database = database
        self.collection_name = collection
        self._collection = None

    def connect(self):
        if self._collection is not None:
            return self._collection
        if not self.uri:
            raise ValueError("MongoDB URI is empty.")
        from pymongo import MongoClient
        client = MongoClient(self.uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        self._collection = client[self.database][self.collection_name]
        return self._collection

    def save_analysis(self, user_id: str, repo_url: str, summary: str) -> None:
        collection = self.connect()
        collection.update_one(
            {"user_id": user_id, "repo_url": repo_url},
            {"$set": {
                "summary": summary[:12000],
                "updated_at": datetime.now(timezone.utc),
            }},
            upsert=True,
        )

    def save_preferences(self, user_id: str, preferences: str) -> None:
        collection = self.connect()
        collection.update_one(
            {"user_id": user_id, "record_type": "preferences"},
            {"$set": {
                "record_type": "preferences",
                "preferences": preferences[:4000],
                "updated_at": datetime.now(timezone.utc),
            }},
            upsert=True,
        )

    def get_preferences(self, user_id: str) -> str:
        record = self.connect().find_one(
            {"user_id": user_id, "record_type": "preferences"},
            {"_id": 0, "preferences": 1},
        )
        return (record or {}).get("preferences", "")

    def get_recent(self, user_id: str, limit: int = 5) -> list[dict[str, Any]]:
        collection = self.connect()
        cursor = collection.find(
            {"user_id": user_id, "record_type": {"$ne": "preferences"}},
            {"_id": 0, "repo_url": 1, "summary": 1, "updated_at": 1},
        ).sort("updated_at", -1).limit(limit)
        return list(cursor)
