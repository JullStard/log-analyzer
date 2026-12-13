from datetime import datetime, timezone

import pytest

from loganalyzer.errors import LogAnalyzerError
from loganalyzer.parser import ParseError, iter_records, parse_line, parse_timestamp

LINE = "2026-09-01T10:00:00Z | ERROR | auth-api | AUTH_FAIL | bad password"


def test_valid_line():
    e = parse_line(LINE)
    assert e.timestamp == datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc)
    assert (e.level, e.source, e.event_code, e.message) == ("ERROR", "auth-api", "AUTH_FAIL", "bad password")


def test_fraction_seconds():
    assert parse_timestamp("2026-09-01T10:00:00.250Z").microsecond == 250000


@pytest.mark.parametrize("ts", [
    "not-a-timestamp", "2026-09-04 09:00:00", "2026-09-01T10:00:00", "2026-09-01T10:00:00+03:00", "",
])
def test_bad_timestamp_format(ts):
    with pytest.raises(ParseError, match="формат даты"):
        parse_timestamp(ts)


def test_nonexistent_date():
    with pytest.raises(ParseError, match="несуществующая"):
        parse_timestamp("2026-02-30T10:00:00Z")


@pytest.mark.parametrize("level", ["NOTICE", "error", "FATAL"])
def test_bad_level(level):
    with pytest.raises(ParseError, match="уровень"):
        parse_line(LINE.replace("ERROR", level))


@pytest.mark.parametrize("line,field", [
    ("2026-09-01T10:00:00Z |  | auth-api | AUTH_FAIL | m", "level"),
    ("2026-09-01T10:00:00Z | ERROR |  | AUTH_FAIL | m", "source"),
    ("2026-09-01T10:00:00Z | ERROR | auth-api |  | m", "eventCode"),
    ("2026-09-01T10:00:00Z | ERROR | auth-api | AUTH_FAIL | ", "message"),
    (" | ERROR | auth-api | AUTH_FAIL | m", "timestamp"),
])
def test_empty_fields(line, field):
    with pytest.raises(ParseError, match=field):
        parse_line(line)


@pytest.mark.parametrize("line", [
    "2026-09-01T10:00:00Z | ERROR | auth-api | AUTH_FAIL",
    LINE + " | extra",
])
def test_wrong_field_count(line):
    with pytest.raises(ParseError, match="полей"):
        parse_line(line)


@pytest.mark.parametrize("line", ["", "   "])
def test_blank_line(line):
    with pytest.raises(ParseError, match="пустая"):
        parse_line(line)


def test_iter_records_is_lazy_and_numbered(make_log):
    path = make_log([LINE, "garbage", LINE])
    gen = iter_records(path)
    assert iter(gen) is gen
    records = list(gen)
    assert [r[0] for r in records] == [1, 2, 3]
    assert records[0][1] is not None and records[1][1] is None and records[1][2]


def test_iter_records_crlf(tmp_path):
    p = tmp_path / "crlf.log"
    p.write_bytes((LINE + "\r\n" + LINE + "\r\n").encode())
    assert all(r[1] is not None for r in iter_records(str(p)))


def test_invalid_utf8_does_not_crash(tmp_path):
    p = tmp_path / "bin.log"
    p.write_bytes(b"\xff\xfe\x00 garbage\n")
    recs = list(iter_records(str(p)))
    assert recs[0][1] is None


def test_missing_file():
    with pytest.raises(LogAnalyzerError, match="не найден"):
        list(iter_records("/no/such/file.log"))


def test_directory(tmp_path):
    with pytest.raises(LogAnalyzerError, match="каталог"):
        list(iter_records(str(tmp_path)))


def test_unreadable_file(tmp_path, monkeypatch):
    import builtins

    def boom(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(builtins, "open", boom)
    with pytest.raises(LogAnalyzerError, match="не удалось открыть"):
        list(iter_records("x.log"))
