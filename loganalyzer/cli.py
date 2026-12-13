"""CLI: разбор аргументов и связывание парсера, фильтра, агрегации и вывода."""
import argparse
import sys
from datetime import datetime, timezone
from typing import List, Optional

from . import __version__
from .aggregator import aggregate
from .errors import LogAnalyzerError
from .filters import EventFilter
from .output import format_text, save_report
from .parser import LEVELS, iter_records

_CLI_FORMATS = (
    "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
)


def parse_cli_datetime(text: str) -> datetime:
    """Дата для --from/--to: 2026-09-05 или 2026-09-05T10:00:00Z (UTC)."""
    for fmt in _CLI_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(
        f"неверная дата {text!r}; ожидается YYYY-MM-DD или YYYY-MM-DDTHH:MM:SSZ")


def parse_levels(text: str) -> frozenset:
    items = [p.strip().upper() for p in text.split(",") if p.strip()]
    bad = [p for p in items if p not in LEVELS]
    if not items or bad:
        raise argparse.ArgumentTypeError(
            f"неверный уровень {', '.join(bad) or text!r}; допустимо: {', '.join(LEVELS)}")
    return frozenset(items)


def positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"нужно целое число, получено {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError("значение должно быть >= 1")
    return value


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="loganalyzer",
        description="Потоковый анализатор журналов: timestamp | level | source | eventCode | message")
    p.add_argument("-i", "--input", required=True, help="путь к файлу журнала")
    p.add_argument("--from", dest="date_from", type=parse_cli_datetime,
                   help="начало интервала, включительно (UTC)")
    p.add_argument("--to", dest="date_to", type=parse_cli_datetime,
                   help="конец интервала, исключительно (UTC)")
    p.add_argument("--level", type=parse_levels,
                   help="уровни через запятую: TRACE,DEBUG,INFO,WARN,ERROR")
    p.add_argument("--source", help="источник (точное совпадение)")
    p.add_argument("--top", type=positive_int, default=5, help="сколько кодов ошибок показать (по умолчанию 5)")
    p.add_argument("--max-errors", type=positive_int, default=20,
                   help="сколько ошибочных строк выводить (по умолчанию 20)")
    p.add_argument("--format", choices=("json", "csv"),
                   help="формат файла отчёта (нужен вместе с --output; по умолчанию json)")
    p.add_argument("-o", "--output", help="куда сохранить отчёт")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.format and not args.output:
        parser.error("--format требует указать --output")
    if args.date_from and args.date_to and args.date_from >= args.date_to:
        parser.error("--from должен быть раньше --to")

    event_filter = EventFilter(args.date_from, args.date_to, args.level, args.source)
    shown = {
        "from": args.date_from.strftime("%Y-%m-%dT%H:%M:%SZ") if args.date_from else None,
        "to": args.date_to.strftime("%Y-%m-%dT%H:%M:%SZ") if args.date_to else None,
        "level": ",".join(l for l in LEVELS if l in args.level) if args.level else None,
        "source": args.source,
    }
    try:
        report = aggregate(iter_records(args.input), event_filter, args.top, args.max_errors)
        print(format_text(report, shown))
        if args.output:
            save_report(report, shown, args.format or "json", args.output)
            print(f"\nОтчёт сохранён: {args.output}")
    except LogAnalyzerError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2
    return 0
