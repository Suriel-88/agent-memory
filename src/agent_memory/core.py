"""Core module: AgentMemory entry point."""

from __future__ import annotations

from typing import Optional

from agent_memory.store import MemoryItem
from agent_memory.layers import HotLayer, WarmLayer, ColdLayer
from agent_memory.filters import SensitiveFilter
from agent_memory.lifecycle import LifecycleManager, LifecycleConfig


class GovernanceConfig:
    """Memory governance rules."""

    def __init__(
        self,
        sensitive_patterns: list[str] | None = None,
        sensitive_patterns_file: str | None = None,
        source_tracking: bool = True,
        conflict_resolution: str = "source_wins",
        dedup_threshold: float = 0.92,
        audit_log: bool = False,
    ):
        self.sensitive_patterns = sensitive_patterns or []
        self.sensitive_patterns_file = sensitive_patterns_file
        self.source_tracking = source_tracking
        self.conflict_resolution = conflict_resolution
        self.dedup_threshold = dedup_threshold
        self.audit_log = audit_log


class AgentMemory:
    """Main memory interface with layered architecture."""

    def __init__(
        self,
        storage_path: str = "./memory_store",
        governance: GovernanceConfig | None = None,
        hot_ttl_hours: int = 24,
        hot_max_items: int = 1000,
        warm_ttl_days: int = 7,
        warm_max_items: int = 5000,
        cold_max_items: int = 50000,
        promote_threshold: float = 0.7,
        distill_threshold: float = 0.85,
        decay_rate: float = 0.05,
    ):
        self.storage_path = storage_path
        self.governance = governance or GovernanceConfig()

        # Initialize layers
        self._hot = HotLayer(ttl_hours=hot_ttl_hours, max_items=hot_max_items)
        self._warm = WarmLayer(storage_path=storage_path, ttl_days=warm_ttl_days, max_items=warm_max_items)
        self._cold = ColdLayer(storage_path=storage_path, max_items=cold_max_items)

        # Initialize governance filter
        self._filter = SensitiveFilter(
            patterns=self.governance.sensitive_patterns,
            patterns_file=self.governance.sensitive_patterns_file,
        )

        # Initialize lifecycle manager
        self._lifecycle = LifecycleManager(
            hot=self._hot,
            warm=self._warm,
            cold=self._cold,
            config=LifecycleConfig(
                promote_threshold=promote_threshold,
                distill_threshold=distill_threshold,
                decay_rate=decay_rate,
            ),
        )

    def store(
        self,
        text: str,
        category: str = "other",
        importance: float = 0.7,
        source: str | None = None,
        metadata: dict | None = None,
    ) -> MemoryItem | None:
        """Store a new memory. Returns None if filtered by governance."""
        if self._filter.should_block(text):
            return None

        # Dedup check
        if self.governance.dedup_threshold < 1.0:
            existing = self._recall_all(text, limit=1)
            if existing and existing[0].score >= self.governance.dedup_threshold:
                existing[0].touch()
                return existing[0]

        item = MemoryItem(
            text=text,
            category=category,
            importance=importance,
            source=source,
            metadata=metadata or {},
            layer="hot",
        )
        self._hot.put(item)
        return item

    def recall(
        self,
        query: str,
        limit: int = 5,
        min_importance: float = 0.0,
        category: str | None = None,
    ) -> list[MemoryItem]:
        """Recall memories relevant to query, searching all layers."""
        results = self._recall_all(query, limit=limit * 2)
        filtered = []
        for mem in results:
            if mem.importance < min_importance:
                continue
            if category and mem.category != category:
                continue
            mem.touch()
            filtered.append(mem)
        return filtered[:limit]

    def _recall_all(self, query: str, limit: int = 10) -> list[MemoryItem]:
        """Search all layers and merge results by relevance score."""
        hot = self._hot.search(query, limit=limit)
        warm = self._warm.search(query, limit=limit)
        cold = self._cold.search(query, limit=limit)
        merged = hot + warm + cold
        merged.sort(key=lambda m: m.score, reverse=True)
        return merged[:limit]

    def cycle(self):
        """Run one lifecycle cycle: promote, demote, expire, cleanup."""
        self._lifecycle.run_cycle()

    def stats(self) -> dict:
        """Return memory statistics."""
        return {
            "hot": {"count": self._hot.count(), "layer": "L1"},
            "warm": {"count": self._warm.count(), "layer": "L2"},
            "cold": {"count": self._cold.count(), "layer": "L3"},
            "total": self._hot.count() + self._warm.count() + self._cold.count(),
        }

    def clean(self, min_importance: float = 0.3):
        """Remove low-importance and expired memories across all layers."""
        self._hot.clean(min_importance=min_importance)
        self._warm.clean(min_importance=min_importance)
        self._cold.clean(min_importance=min_importance)

    def forget(self, memory_id: str) -> bool:
        """Delete a specific memory by ID."""
        return (
            self._hot.delete(memory_id)
            or self._warm.delete(memory_id)
            or self._cold.delete(memory_id)
        )
