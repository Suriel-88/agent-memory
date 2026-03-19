"""Example: Basic agent memory usage."""

from agent_memory import AgentMemory

# Initialize memory with default settings
memory = AgentMemory(storage_path="./my_agent_memory")

# Store user preferences
memory.store(
    text="User prefers short, direct answers",
    category="preference",
    importance=0.9,
    source="conversation_2026_03_19"
)

# Store a fact
memory.store(
    text="User is working on an AI agent project",
    category="fact",
    importance=0.8,
    source="conversation_2026_03_19"
)

# Store some event
memory.store(
    text="Had a productive meeting about the new startup direction",
    category="event",
    importance=0.7,
    source="conversation_2026_03_19"
)

# Later: recall relevant memories
print("=== Recall: How should I respond? ===")
results = memory.recall("how should I answer the user?")
for mem in results:
    print(f"[{mem.score:.2f}] {mem.text}")

print("\n=== All memories ===")
stats = memory.stats()
print(f"Total memories: {stats['total']}")
print(f"  L1 (Hot): {stats['hot']['count']}")
print(f"  L2 (Warm): {stats['warm']['count']}")
print(f"  L3 (Cold): {stats['cold']['count']}")

# Run lifecycle (promote, demote, cleanup)
print("\n=== Running lifecycle cycle ===")
memory.cycle()
print("Done!")
