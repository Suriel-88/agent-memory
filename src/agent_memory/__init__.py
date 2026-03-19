"""agent-memory: Layered memory system for AI agents."""

__version__ = "0.1.0"

from agent_memory.store import MemoryItem
from agent_memory.core import AgentMemory, GovernanceConfig

__all__ = ["AgentMemory", "GovernanceConfig", "MemoryItem"]
