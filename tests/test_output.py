import csv
import io
import json

import pytest

from loganalyzer.aggregator import aggregate
from loganalyzer.errors import LogAnalyzerError
from loganalyzer.filters import EventFilter
from loganalyzer.output import format_text, save_report, to_json, write_csv
from loganalyzer.parser import iter_records

FILTERS = {"from": None, "to": None, "level": "ERROR", "source": None}


@pytest.fixture
def report(make_log):
    lines = ["2026-09-01T10:00:00Z | ERROR | a | E1 | m", "broken", "2026-09-01T10:00:01Z | INFO | b | I1 | m"]
    return aggregate(iter_records(make_log(lines)), EventFilter())


def test_text_contains_numbers_and_line_number(report):
    text = format_text(report, FILTERS)
    assert "Всего строк: 3" in text
    assert "строка 2:" in text
    assert "level=ERROR" in text
    assert "E1" in text


def test_text_empty_file(make_log):
    r = aggregate(iter_records(make_log([])), EventFilter())
    text = format_text(r, {"level": None})
    assert "Файл пуст" in text and "Фильтры: нет" in text and "(нет данных)" in text


def test_text_reports_hidden_errors(make_log):
    r = aggregate(iter_records(make_log(["x"] * 4)), EventFilter(), max_errors=2)
    assert "и ещё 2" in format_text(r, {})


def test_json_roundtrip(report):
    data = json.loads(to_json(report, FILTERS))
    assert data["lines"] == {"total": 3, "valid": 2, "malformed": 1}
    assert data["matched_events"] == 2
    assert data["top_error_codes"] == [{"code": "E1", "count": 1}]
    assert data["malformed_lines"][0]["line"] == 2
    assert data["filters"]["level"] == "ERROR"


def test_csv_content(report):
    buf = io.StringIO()
    write_csv(report, FILTERS, buf)
    rows = list(csv.reader(io.StringIO(buf.getvalue())))
    assert rows[0] == ["section", "key", "value"]
    assert ["lines", "malformed", "1"] in rows
    assert ["filter", "level", "ERROR"] in rows
    assert ["top_error_code", "E1", "1"] in rows
    assert ["malformed_line", "2", "ожидалось 5 полей, получено 1"] in rows


def test_save_creates_directories(report, tmp_path):
    target = tmp_path / "deep" / "dir" / "r.json"
    save_report(report, FILTERS, "json", str(target))
    assert json.loads(target.read_text(encoding="utf-8"))["lines"]["total"] == 3


def test_save_csv(report, tmp_path):
    target = tmp_path / "r.csv"
    save_report(report, FILTERS, "csv", str(target))
    assert target.read_text(encoding="utf-8").startswith("section,key,value")


def test_save_unknown_format(report, tmp_path):
    with pytest.raises(LogAnalyzerError, match="формат"):
        save_report(report, FILTERS, "xml", str(tmp_path / "r.xml"))


def test_save_to_directory_fails(report, tmp_path):
    with pytest.raises(LogAnalyzerError, match="не удалось записать"):
        save_report(report, FILTERS, "json", str(tmp_path))
