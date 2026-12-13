"""Парсер строк журнала: timestamp | level | source | eventCode | message."""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterator, Optional, Tuple

from .errors import LogAnalyzerError

LEVELS = ("TRACE", "DEBUG", "INFO", "WARN", "ERROR")
FIELD_NAMES = ("timestamp", "level", "source", "eventCode", "message")
_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$")


class ParseError(ValueError):
    """Строка журнала повреждена; текст ошибки - причина."""


@dataclass(frozen=True)
class LogEvent:
    timestamp: datetime
    level: str
    source: str
    event_code: str
    message: str


def parse_timestamp(text: str) -> datetime:
    """ISO 8601 UTC (YYYY-MM-DDTHH:MM:SS[.ffffff]Z) -> aware datetime."""
    if not _TS_RE.match(text):
        raise ParseError(f"неверный формат даты: {text!r}")
    fmt = "%Y-%m-%dT%H:%M:%S.%fZ" if "." in text else "%Y-%m-%dT%H:%M:%SZ"
    try:
        return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
    except ValueError:
        raise ParseError(f"несуществующая дата: {text!r}") from None


def parse_line(line: str) -> LogEvent:
    """Разбирает одну строку (без символа конца строки) или бросает ParseError."""
    if not line.strip():
        raise ParseError("пустая строка")
    parts = [p.strip() for p in line.split("|")]
    if len(parts) != len(FIELD_NAMES):
        raise ParseError(f"ожидалось {len(FIELD_NAMES)} полей, получено {len(parts)}")
    for name, value in zip(FIELD_NAMES, parts):
        if not value:
            raise ParseError(f"пустое поле: {name}")
    ts_text, level, source, code, message = parts
    timestamp = parse_timestamp(ts_text)
    if level not in LEVELS:
        raise ParseError(f"неверный уровень: {level!r}")
    return LogEvent(timestamp, level, source, code, message)


def iter_records(path: str) -> Iterator[Tuple[int, Optional[LogEvent], Optional[str]]]:
    """Читает файл построчно (в памяти только одна строка).

    Выдаёт (номер_строки, событие, None) для корректной строки
    и (номер_строки, None, причина) для повреждённой.
    """
    try:
        handle = open(path, "r", encoding="utf-8", errors="replace", newline=None)
    except FileNotFoundError:
        raise LogAnalyzerError(f"файл не найден: {path}") from None
    except IsADirectoryError:
        raise LogAnalyzerError(f"это каталог, а не файл: {path}") from None
    except OSError as exc:
        raise LogAnalyzerError(f"не удалось открыть файл {path}: {exc.strerror}") from None
    with handle:
        for number, raw in enumerate(handle, start=1):
            line = raw.rstrip("\n")
            try:
                yield number, parse_line(line), None
            except ParseError as exc:
                yield number, None, str(exc)
