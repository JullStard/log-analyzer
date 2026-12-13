"""Агрегация: счётчики строк, уровней, источников и top-N кодов ошибок."""
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable, List, Tuple

from .filters import EventFilter
from .parser import LEVELS

ERROR_LEVEL = "ERROR"


@dataclass
class Report:
    total_lines: int = 0
    valid_lines: int = 0
    malformed_lines: int = 0
    matched_events: int = 0
    levels: List[Tuple[str, int]] = field(default_factory=list)
    sources: List[Tuple[str, int]] = field(default_factory=list)
    top_error_codes: List[Tuple[str, int]] = field(default_factory=list)
    malformed: List[Tuple[int, str]] = field(default_factory=list)  # первые max_errors


def _ordered(counter: Counter) -> List[Tuple[str, int]]:
    """Детерминированный порядок: по убыванию счётчика, затем по имени."""
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def aggregate(records: Iterable, event_filter: EventFilter, top: int = 5,
              max_errors: int = 20) -> Report:
    """Потребляет поток записей, хранит только счётчики.

    Список повреждённых строк ограничен max_errors (счётчик malformed_lines
    при этом считает все).
    Top-N: самые частые eventCode среди прошедших фильтр событий уровня ERROR.
    """
    report = Report()
    levels, sources, errors = Counter(), Counter(), Counter()
    for number, event, reason in records:
        report.total_lines += 1
        if event is None:
            report.malformed_lines += 1
            if len(report.malformed) < max_errors:
                report.malformed.append((number, reason))
            continue
        report.valid_lines += 1
        if not event_filter.matches(event):
            continue
        report.matched_events += 1
        levels[event.level] += 1
        sources[event.source] += 1
        if event.level == ERROR_LEVEL:
            errors[event.event_code] += 1
    report.levels = [(name, levels[name]) for name in LEVELS]
    report.sources = _ordered(sources)
    report.top_error_codes = _ordered(errors)[:top]
    return report
