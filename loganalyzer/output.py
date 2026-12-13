"""Вывод: текст для терминала, сохранение в JSON или CSV."""
import csv
import json
import os
from typing import Dict

from .aggregator import Report
from .errors import LogAnalyzerError


def report_to_dict(report: Report, filters: Dict[str, object]) -> Dict[str, object]:
    return {
        "filters": filters,
        "lines": {
            "total": report.total_lines,
            "valid": report.valid_lines,
            "malformed": report.malformed_lines,
        },
        "matched_events": report.matched_events,
        "by_level": [{"level": k, "count": v} for k, v in report.levels],
        "by_source": [{"source": k, "count": v} for k, v in report.sources],
        "top_error_codes": [{"code": k, "count": v} for k, v in report.top_error_codes],
        "malformed_lines": [{"line": n, "reason": r} for n, r in report.malformed],
    }


def format_text(report: Report, filters: Dict[str, object]) -> str:
    out = ["=== Сводка по журналу ==="]
    if report.total_lines == 0:
        out.append("Файл пуст: записей для анализа нет.")
    out.append(f"Всего строк: {report.total_lines}")
    out.append(f"Корректных строк: {report.valid_lines}")
    out.append(f"Ошибочных строк: {report.malformed_lines}")
    out.append(f"Событий после фильтрации: {report.matched_events}")
    active = {k: v for k, v in filters.items() if v is not None}
    out.append("Фильтры: " + (", ".join(f"{k}={v}" for k, v in active.items()) or "нет"))
    out.append("")
    out.append("По уровням:")
    out.extend(f"  {name:<6} {count}" for name, count in report.levels)
    out.append("")
    out.append("По источникам:")
    out.extend(f"  {name:<20} {count}" for name, count in report.sources) if report.sources else out.append("  (нет данных)")
    out.append("")
    out.append("Топ кодов ошибок (уровень ERROR):")
    out.extend(f"  {name:<24} {count}" for name, count in report.top_error_codes) if report.top_error_codes else out.append("  (нет данных)")
    if report.malformed:
        out.append("")
        out.append("Ошибочные строки:")
        out.extend(f"  строка {number}: {reason}" for number, reason in report.malformed)
        hidden = report.malformed_lines - len(report.malformed)
        if hidden > 0:
            out.append(f"  ... и ещё {hidden}")
    return "\n".join(out)


def to_json(report: Report, filters: Dict[str, object]) -> str:
    return json.dumps(report_to_dict(report, filters), ensure_ascii=False, indent=2) + "\n"


def write_csv(report: Report, filters: Dict[str, object], handle) -> None:
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["section", "key", "value"])
    writer.writerow(["lines", "total", report.total_lines])
    writer.writerow(["lines", "valid", report.valid_lines])
    writer.writerow(["lines", "malformed", report.malformed_lines])
    writer.writerow(["events", "matched", report.matched_events])
    for key, value in filters.items():
        if value is not None:
            writer.writerow(["filter", key, value])
    for name, count in report.levels:
        writer.writerow(["level", name, count])
    for name, count in report.sources:
        writer.writerow(["source", name, count])
    for name, count in report.top_error_codes:
        writer.writerow(["top_error_code", name, count])
    for number, reason in report.malformed:
        writer.writerow(["malformed_line", number, reason])


def save_report(report: Report, filters: Dict[str, object], fmt: str, path: str) -> None:
    """Сохраняет отчёт в JSON или CSV; создаёт недостающие каталоги."""
    try:
        folder = os.path.dirname(os.path.abspath(path))
        os.makedirs(folder, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            if fmt == "json":
                handle.write(to_json(report, filters))
            elif fmt == "csv":
                write_csv(report, filters, handle)
            else:
                raise LogAnalyzerError(f"неизвестный формат: {fmt}")
    except OSError as exc:
        raise LogAnalyzerError(f"не удалось записать {path}: {exc.strerror}") from None
