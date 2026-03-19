# agent-memory

> Layered memory system for AI agents. Store, recall, and manage knowledge across sessions.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![PyPI](https://img.shields.io/pypi/v/agent-memory)](https://pypi.org/project/agent-memory/)

---

## Why agent-memory?

Every AI agent needs memory, but current solutions are either too simple (plain vector search) or too complex (full knowledge graphs). Most agent developers end up building custom memory systems from scratch — and hitting the same problems:

- **Memory pollution** — junk accumulates, recall quality degrades over time
- **No lifecycle management** — memories never expire, never get cleaned
- **No single source of truth** — memories scattered across vector DB, files, and session state
- **Conflicts** — old vector memories contradict updated source files
- **No governance** — sensitive data leaks into memory stores

`agent-memory` solves this with a **layered architecture** inspired by how human memory actually works.

---

## Architecture

```
┌─────────────────────────────────────────┐
│              agent-memory               │
├─────────────┬─────────────┬─────────────┤
│   L1 Hot    │  L2 Warm    │  L3 Cold    │
│  (session)  │  (weekly)   │ (long-term) │
│  in-memory  │   SQLite    │  VectorDB   │
│  TTL: 24h   │  TTL: 7d    │  TTL: ∞/manual │
├─────────────┴─────────────┴─────────────┤
│           Lifecycle Manager             │
│  (auto-promote, demote, expire, dedup)  │
├─────────────────────────────────────────┤
│           Governance Layer              │
│  (sensitive filter, source tracking,    │
│   conflict resolution, audit log)       │
├─────────────────────────────────────────┤
│           Storage Backends              │
│  (LanceDB · SQLite)                     │
└─────────────────────────────────────────┘
```

### Three-Layer Memory

| Layer | Scope | Storage | TTL | Use Case |
|-------|-------|---------|-----|----------|
| **L1 Hot** | Current session | In-memory dict | 24 hours | Active context, working memory |
| **L2 Warm** | This week | SQLite | 7 days | Recent events, short-term knowledge |
| **L3 Cold** | Long-term | Vector DB (optional) | Manual/∞ | Distilled insights, core knowledge |

Memories automatically flow between layers based on access frequency, importance scores, and age.

---

## Quick Start

### Install

```bash
pip install agent-memory
```

### Basic Usage

```python
from agent_memory import AgentMemory

memory = AgentMemory()

# Store a memory
memory.store(
    text="User prefers concise responses",
    category="preference",
    importance=0.9
)

# Recall relevant memories
results = memory.recall("how should I respond to the user?", limit=5)
for mem in results:
    print(f"[{mem.score:.2f}] {mem.text}")

# Lifecycle: promote important L1 → L2, distill L2 → L3
memory.cycle()
```

### With Governance

```python
from agent_memory import AgentMemory, GovernanceConfig

memory = AgentMemory(
    governance=GovernanceConfig(
        sensitive_patterns=["password", "api_key", "secret"],
        dedup_threshold=0.92        # auto-deduplicate similar memories
    )
)
```

### CLI

```bash
# Search memories
agent-memory recall "user preferences" --limit 5

# Store a memory
agent-memory store "Project deadline is March 30" --category fact --importance 0.8

# Run lifecycle maintenance
agent-memory cycle

# Audit: show memory stats
agent-memory stats

# Clean: remove expired and low-importance memories
agent-memory clean --min-importance 0.3
```

---

## Features

- **Layered Architecture** — Hot/Warm/Cold memory tiers with automatic promotion and demotion
- **Lifecycle Management** — TTL expiration, importance decay, auto-cleanup, deduplication
- **Governance** — Sensitive data filtering, source tracking (coming), conflict resolution (coming), audit logging (coming)
- **Multiple Backends** — LanceDB (optional), SQLite, in-memory
- **Source of Truth** — File-backed memories stay in sync (coming)
- **Framework Agnostic** — Works with any AI agent framework
- **CLI Tool** — Inspect, search, maintain, and clean memories from the terminal
- **Python SDK** — Simple API, type-hinted

---

## Configuration

```python
from agent_memory import AgentMemory

memory = AgentMemory(
    storage_path="./memory_store",
    # Layer settings
    hot_ttl_hours=24,
    hot_max_items=1000,
    warm_ttl_days=7,
    warm_max_items=5000,
    cold_max_items=50000,
    # Lifecycle settings
    promote_threshold=0.7,    # importance to promote L1 → L2
    distill_threshold=0.85,    # importance to distill L2 → L3
    decay_rate=0.05,          # daily importance decay
)
```

Or via YAML config file (coming soon):

```yaml
# agent-memory.yaml
storage:
  path: ./memory_store

layers:
  hot:
    ttl_hours: 24
    max_items: 1000
  warm:
    ttl_days: 7
    max_items: 5000
```

---

## Roadmap

- [x] Core memory store/recall with importance scoring
- [x] Three-layer architecture (L1/L2/L3)
- [x] TTL and auto-cleanup
- [x] Sensitive data filtering
- [x] CLI tool
- [ ] YAML configuration file support
- [ ] Vector search for cold layer (LanceDB)
- [ ] Source file sync and conflict resolution
- [ ] Dashboard (web UI for memory visualization)
- [ ] Memory analytics and insights

---

## Contributing

We welcome contributions! Please read our [Contributing Guide](CONTRIBUTING.md) for details.

---

## License

MIT License. See [LICENSE](LICENSE) for details.
