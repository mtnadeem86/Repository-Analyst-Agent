"""Optional MongoDB Atlas long-term memory. Failures never stop the app."""
import hashlib
from datetime import datetime, timezone

from pymongo import MongoClient
from pymongo.errors import PyMongoError


class MemoryStore:
    def __init__(self, uri: str, passphrase: str):
        self.user = hashlib.sha256(passphrase.encode()).hexdigest()
        self.col = None
        try:
            client = MongoClient(uri, serverSelectionTimeoutMS=4000)
            client.admin.command("ping")
            self.col = client["repopilot"]["memory"]
        except (PyMongoError, ValueError):
            pass

    @property
    def connected(self) -> bool:
        return self.col is not None

    def load(self) -> dict:
        try:
            return self.col.find_one({"_id": self.user}) or {}
        except (PyMongoError, AttributeError):
            return {}

    def _update(self, change: dict) -> bool:
        try:
            self.col.update_one({"_id": self.user}, change, upsert=True)
            return True
        except (PyMongoError, AttributeError):
            return False

    def save_preferences(self, style: str, model: str) -> bool:
        return self._update({"$set": {"preferences": {"style": style, "model": model}}})

    def add_repository(self, name: str) -> bool:
        repos = [r for r in self.load().get("repositories", []) if r["name"] != name]
        repos.insert(0, {"name": name, "at": datetime.now(timezone.utc).isoformat()})
        return self._update({"$set": {"repositories": repos[:20]}})

    def forget(self) -> bool:
        try:
            self.col.delete_one({"_id": self.user})
            return True
        except (PyMongoError, AttributeError):
            return False
