"""Basic tests for agent-memory."""

import os
import shutil
import tempfile

import pytest

from agent_memory import AgentMemory, GovernanceConfig, MemoryItem


@pytest.fixture
def tmp_path():
    path = tempfile.mkdtemp(prefix="agent_memory_test_")
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def memory(tmp_path):
    return AgentMemory(storage_path=tmp_path)


class TestStore:
    def test_store_basic(self, memory):
        item = memory.store("User prefers dark mode", category="preference", importance=0.8)
        assert item is not None
        assert item.text == "User prefers dark mode"
        assert item.category == "preference"
        assert item.importance == 0.8

    def test_store_returns_none_when_filtered(self, tmp_path):
        mem = AgentMemory(
            storage_path=tmp_path,
            governance=GovernanceConfig(sensitive_patterns=["password", "secret"]),
        )
        result = mem.store("my password is 12345")
        assert result is None

    def test_store_increments_count(self, memory):
        memory.store("test memory one")
        memory.store("test memory two")
        assert memory.stats()["hot"]["count"] == 2


class TestRecall:
    def test_recall_finds_relevant(self, memory):
        memory.store("User prefers dark mode", category="preference")
        memory.store("Meeting scheduled for Monday", category="event")
        results = memory.recall("dark mode")
        assert len(results) > 0
        assert "dark" in results[0].text.lower()

    def test_recall_empty(self, memory):
        results = memory.recall("nonexistent query xyz")
        assert results == []

    def test_recall_respects_limit(self, memory):
        for i in range(10):
            memory.store(f"memory item number {i}")
        results = memory.recall("memory item", limit=3)
        assert len(results) <= 3

    def test_recall_filters_by_category(self, memory):
        memory.store("dark mode preference", category="preference")
        memory.store("dark theme event", category="event")
        results = memory.recall("dark", category="preference")
        assert all(r.category == "preference" for r in results)


class TestLifecycle:
    def test_cycle_promotes_important(self, tmp_path):
        mem = AgentMemory(storage_path=tmp_path, promote_threshold=0.5)
        mem.store("important fact", importance=0.9)
        mem.store("trivial note", importance=0.2)
        mem.cycle()
        # Important memory should have moved to warm
        assert mem.stats()["hot"]["count"] <= 1

    def test_clean_removes_low_importance(self, memory):
        memory.store("keep this", importance=0.9)
        memory.store("remove this", importance=0.1)
        memory.clean(min_importance=0.5)
        assert memory.stats()["hot"]["count"] == 1


class TestGovernance:
    def test_sensitive_filter_blocks(self, tmp_path):
        mem = AgentMemory(
            storage_path=tmp_path,
            governance=GovernanceConfig(sensitive_patterns=["api_key", "token"]),
        )
        assert mem.store("my api_key is abc123") is None
        assert mem.store("safe memory text") is not None

    def test_forget_deletes(self, memory):
        item = memory.store("delete me")
        assert memory.forget(item.id) is True
        assert memory.stats()["hot"]["count"] == 0


class TestStats:
    def test_stats_structure(self, memory):
        s = memory.stats()
        assert "hot" in s
        assert "warm" in s
        assert "cold" in s
        assert "total" in s
        assert s["total"] == 0
