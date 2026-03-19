"""Memory layers: Hot (L1), Warm (L2), Cold (L3)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from typing import Optional

from agent_memory.store import MemoryItem


class HotLayer:
    """L1 Hot memory: in-memory dict, fast access, short TTL."""

    def __init__(self, ttl_hours: int = 24, max_items: int = 1000):
        self.ttl_seconds = ttl_hours * 3600
        self.max_items = max_items
        self._store: dict[str, MemoryItem] = {}

    def put(self, item: MemoryItem):
        item.layer = "hot"
        self._store[item.id] = item
        # Evict oldest if over capacity
        if len(self._store) > self.max_items:
            oldest_id = min(self._store, key=lambda k: self._store[k].created_at)
            del self._store[oldest_id]

    def get(self, memory_id: str) -> Optional[MemoryItem]:
        return self._store.get(memory_id)

    def search(self, query: str, limit: int = 10) -> list[MemoryItem]:
        """Simple keyword search for hot layer (no vector DB needed)."""
        query_lower = query.lower()
        scored = []
        for item in self._store.values():
            if self._is_expired(item):
                continue
            score = _text_similarity(query_lower, item.text.lower())
            if score > 0.1:
                item.score = score
                scored.append(item)
        scored.sort(key=lambda m: m.score, reverse=True)
        return scored[:limit]

    def count(self) -> int:
        return len(self._store)

    def clean(self, min_importance: float = 0.3):
        expired = [
            mid for mid, m in self._store.items()
            if self._is_expired(m) or m.importance < min_importance
        ]
        for mid in expired:
            del self._store[mid]

    def delete(self, memory_id: str) -> bool:
        if memory_id in self._store:
            del self._store[memory_id]
            return True
        return False

    def get_all(self) -> list[MemoryItem]:
        return [m for m in self._store.values() if not self._is_expired(m)]

    def _is_expired(self, item: MemoryItem) -> bool:
        return (time.time() - item.created_at) > self.ttl_seconds


class WarmLayer:
    """L2 Warm memory: SQLite-backed, medium TTL."""

    def __init__(self, storage_path: str, ttl_days: int = 7, max_items: int = 5000):
        self.ttl_seconds = ttl_days * 86400
        self.max_items = max_items
        os.makedirs(storage_path, exist_ok=True)
        self._db_path = os.path.join(storage_path, "warm.db")
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    category TEXT DEFAULT 'other',
                    importance REAL DEFAULT 0.7,
                    source TEXT,
                    created_at REAL,
                    accessed_at REAL,
                    access_count INTEGER DEFAULT 0,
                    layer TEXT DEFAULT 'warm',
                    metadata TEXT DEFAULT '{}'
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_importance ON memories(importance)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_created ON memories(created_at)")

    def put(self, item: MemoryItem):
        item.layer = "warm"
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO memories
                   (id, text, category, importance, source, created_at, accessed_at, access_count, layer, metadata)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item.id, item.text, item.category, item.importance,
                    item.source, item.created_at, item.accessed_at,
                    item.access_count, "warm", json.dumps(item.metadata),
                ),
            )
            # Evict if over capacity
            count = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            if count > self.max_items:
                conn.execute(
                    "DELETE FROM memories WHERE id IN "
                    "(SELECT id FROM memories ORDER BY importance ASC, created_at ASC LIMIT ?)",
                    (count - self.max_items,),
                )

    def search(self, query: str, limit: int = 10) -> list[MemoryItem]:
        """Keyword search on SQLite (warm layer)."""
        query_lower = query.lower()
        now = time.time()
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM memories WHERE created_at > ?",
                (now - self.ttl_seconds,),
            ).fetchall()

        results = []
        for row in rows:
            item = self._row_to_item(row)
            score = _text_similarity(query_lower, item.text.lower())
            if score > 0.1:
                item.score = score
                results.append(item)
        results.sort(key=lambda m: m.score, reverse=True)
        return results[:limit]

    def count(self) -> int:
        with sqlite3.connect(self._db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]

    def clean(self, min_importance: float = 0.3):
        now = time.time()
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "DELETE FROM memories WHERE importance < ? OR created_at < ?",
                (min_importance, now - self.ttl_seconds),
            )

    def delete(self, memory_id: str) -> bool:
        with sqlite3.connect(self._db_path) as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cursor.rowcount > 0

    def get_all(self) -> list[MemoryItem]:
        now = time.time()
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM memories WHERE created_at > ?",
                (now - self.ttl_seconds,),
            ).fetchall()
        return [self._row_to_item(row) for row in rows]

    @staticmethod
    def _row_to_item(row) -> MemoryItem:
        return MemoryItem(
            id=row[0], text=row[1], category=row[2], importance=row[3],
            source=row[4], created_at=row[5], accessed_at=row[6],
            access_count=row[7], layer=row[8], metadata=json.loads(row[9] or "{}"),
        )


class ColdLayer:
    """L3 Cold memory: vector DB backed, long-term storage."""

    def __init__(self, storage_path: str, max_items: int = 50000):
        self.max_items = max_items
        self._storage_path = storage_path
        self._db_path = os.path.join(storage_path, "cold.db")
        os.makedirs(storage_path, exist_ok=True)
        self._init_db()
        self._vector_db = None  # lazy init

    def _init_db(self):
        """SQLite for metadata, vector DB for embeddings."""
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    category TEXT DEFAULT 'other',
                    importance REAL DEFAULT 0.7,
                    source TEXT,
                    created_at REAL,
                    accessed_at REAL,
                    access_count INTEGER DEFAULT 0,
                    layer TEXT DEFAULT 'cold',
                    metadata TEXT DEFAULT '{}'
                )
            """)

    def _get_vector_db(self):
        """Lazy-init LanceDB connection."""
        if self._vector_db is None:
            try:
                import lancedb
                db_dir = os.path.join(self._storage_path, "vectors")
                self._vector_db = lancedb.connect(db_dir)
            except ImportError:
                self._vector_db = None
        return self._vector_db

    def put(self, item: MemoryItem):
        item.layer = "cold"
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO memories
                   (id, text, category, importance, source, created_at, accessed_at, access_count, layer, metadata)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item.id, item.text, item.category, item.importance,
                    item.source, item.created_at, item.accessed_at,
                    item.access_count, "cold", json.dumps(item.metadata),
                ),
            )

    def search(self, query: str, limit: int = 10) -> list[MemoryItem]:
        """Search cold layer. Uses vector DB if available, falls back to keyword."""
        # For MVP: keyword search on SQLite (vector search in v0.2)
        query_lower = query.lower()
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute("SELECT * FROM memories").fetchall()

        results = []
        for row in rows:
            item = WarmLayer._row_to_item(row)
            item.layer = "cold"
            score = _text_similarity(query_lower, item.text.lower())
            if score > 0.05:
                item.score = score * 0.9  # slight penalty for cold memories
                results.append(item)
        results.sort(key=lambda m: m.score, reverse=True)
        return results[:limit]

    def count(self) -> int:
        with sqlite3.connect(self._db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]

    def clean(self, min_importance: float = 0.3):
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("DELETE FROM memories WHERE importance < ?", (min_importance,))

    def delete(self, memory_id: str) -> bool:
        with sqlite3.connect(self._db_path) as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cursor.rowcount > 0

    def get_all(self) -> list[MemoryItem]:
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute("SELECT * FROM memories").fetchall()
        items = [WarmLayer._row_to_item(row) for row in rows]
        for item in items:
            item.layer = "cold"
        return items


def _text_similarity(query: str, text: str) -> float:
    """Simple word-overlap similarity. Replaced by vector search in v0.2."""
    query_words = set(query.split())
    text_words = set(text.split())
    if not query_words or not text_words:
        return 0.0
    overlap = query_words & text_words
    return len(overlap) / max(len(query_words), 1)
