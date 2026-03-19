"""Memory item data model and storage utilities."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MemoryItem:
    """A single memory unit."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    text: str = ""
    category: str = "other"
    importance: float = 0.7
    source: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    accessed_at: float = field(default_factory=time.time)
    access_count: int = 0
    layer: str = "hot"
    metadata: dict = field(default_factory=dict)
    score: float = 0.0

    def touch(self):
        """Update access timestamp and count."""
        self.accessed_at = time.time()
        self.access_count += 1

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "category": self.category,
            "importance": self.importance,
            "source": self.source,
            "created_at": self.created_at,
            "accessed_at": self.accessed_at,
            "access_count": self.access_count,
            "layer": self.layer,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> MemoryItem:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
