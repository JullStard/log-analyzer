"""Фильтрация событий: интервал [start, end), уровни, источник."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, FrozenSet

from .parser import LogEvent


@dataclass(frozen=True)
class EventFilter:
    start: Optional[datetime] = None  # включительно
    end: Optional[datetime] = None  # исключительно
    levels: Optional[FrozenSet[str]] = None
    source: Optional[str] = None

    def matches(self, event: LogEvent) -> bool:
        if self.start is not None and event.timestamp < self.start:
            return False
        if self.end is not None and event.timestamp >= self.end:
            return False
        if self.levels is not None and event.level not in self.levels:
            return False
        if self.source is not None and event.source != self.source:
            return False
        return True
