"""Sensitive data filtering and governance."""

from __future__ import annotations

import os
import re
from typing import Optional


class SensitiveFilter:
    """Filter memories containing sensitive data before storage."""

    def __init__(
        self,
        patterns: Optional[list[str]] = None,
        patterns_file: Optional[str] = None,
    ):
        self._patterns: list[re.Pattern] = []
        # Load inline patterns
        for p in (patterns or []):
            self._patterns.append(re.compile(re.escape(p), re.IGNORECASE))
        # Load patterns from file
        if patterns_file and os.path.exists(patterns_file):
            self._load_file(patterns_file)

    def _load_file(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    self._patterns.append(re.compile(re.escape(line), re.IGNORECASE))

    def should_block(self, text: str) -> bool:
        """Return True if text contains any sensitive pattern."""
        for pattern in self._patterns:
            if pattern.search(text):
                return True
        return False

    def redact(self, text: str, replacement: str = "[REDACTED]") -> str:
        """Replace sensitive patterns in text."""
        result = text
        for pattern in self._patterns:
            result = pattern.sub(replacement, result)
        return result

    @property
    def pattern_count(self) -> int:
        return len(self._patterns)
