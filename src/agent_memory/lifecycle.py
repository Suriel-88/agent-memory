"""Memory lifecycle management: promote, demote, expire, cleanup."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agent_memory.layers import ColdLayer, HotLayer, WarmLayer


@dataclass
class LifecycleConfig:
    """Lifecycle configuration."""

    promote_threshold: float = 0.7
    distill_threshold: float = 0.85
    decay_rate: float = 0.05
    cleanup_interval: int = 3600


class LifecycleManager:
    """Manages memory flow between layers."""

    def __init__(
        self,
        hot: HotLayer,
        warm: WarmLayer,
        cold: ColdLayer,
        config: LifecycleConfig | None = None,
    ):
        self._hot = hot
        self._warm = warm
        self._cold = cold
        self._config = config or LifecycleConfig()
        self._last_cleanup = time.time()

    def run_cycle(self):
        """Execute one full lifecycle cycle."""
        self._expire_hot()
        self._promote_hot_to_warm()
        self._distill_warm_to_cold()
        self._apply_decay()
        self._cleanup_expired()

    def _expire_hot(self):
        """Remove expired items from hot layer."""
        self._hot.clean(min_importance=0.0)

    def _promote_hot_to_warm(self):
        """Promote high-importance hot memories to warm layer."""
        for item in self._hot.get_all():
            if item.importance >= self._config.promote_threshold:
                self._warm.put(item)
                self._hot.delete(item.id)

    def _distill_warm_to_cold(self):
        """Distill high-value warm memories to cold (long-term) storage."""
        for item in self._warm.get_all():
            if item.importance >= self._config.distill_threshold:
                self._cold.put(item)
                self._warm.delete(item.id)

    def _apply_decay(self):
        """Apply importance decay to unaccessed memories in warm layer."""
        now = time.time()
        for item in self._warm.get_all():
            days_since_access = (now - item.accessed_at) / 86400
            if days_since_access > 1:
                decay = self._config.decay_rate * days_since_access
                item.importance = max(0.0, item.importance - decay)
                self._warm.put(item)  # update in storage

    def _cleanup_expired(self):
        """Periodic cleanup of all layers."""
        now = time.time()
        if now - self._last_cleanup < self._config.cleanup_interval:
            return
        self._hot.clean(min_importance=0.1)
        self._warm.clean(min_importance=0.2)
        self._cold.clean(min_importance=0.1)
        self._last_cleanup = now
