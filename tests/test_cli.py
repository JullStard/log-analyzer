import json
import os
import subprocess
import sys

import pytest

from loganalyzer.cli import main, parse_cli_datetime, parse_levels, positive_int
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_helpers():
    assert parse_cli_datetime("2026-09-05").hour == 0
    assert parse_cli_datetime("2026-09-05T10:30:00Z").minute == 30
    assert parse_cli_datetime("2026-09-05T10:30:00.5").microsecond == 500000
    with pytest.raises(argparse.ArgumentTypeError):
        parse_cli_datetime("05.09.2026")
    assert parse_levels("error, warn") == frozenset({"ERROR", "WARN"})
    for bad in ("fatal", "", "ERROR,NOPE"):
        with pytest.raises(argparse.ArgumentTypeError):
            parse_levels(bad)
    assert positive_int("3") == 3
    for bad in ("0", "-1", "abc"):
        with pytest.raises(argparse.ArgumentTypeError):
            positive_int(bad)


def test_basic_run(good_log, capsys):
    assert main(["--input", good_log]) == 0
    out = capsys.readouterr().out
    assert "Корректных строк: 5" in out


def test_combined_filters_cli(good_log, capsys):
    code = main(["-i", good_log, "--from", "2026-09-01", "--to", "2026-09-02",
                 "--level", "error", "--source", "orders-api"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Событий после фильтрации: 1" in out
    assert "from=2026-09-01T00:00:00Z" in out


def test_boundary_dates_cli(good_log, capsys):
    main(["-i", good_log, "--from", "2026-09-01T10:00:00Z", "--to", "2026-09-01T12:00:00Z"])
    assert "Событий после фильтрации: 2" in capsys.readouterr().out


def test_json_output(good_log, tmp_path, capsys):
    target = tmp_path / "out" / "r.json"
    assert main(["-i", good_log, "--top", "1", "--format", "json", "-o", str(target)]) == 0
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["top_error_codes"] == [{"code": "AUTH_FAIL", "count": 2}]
    assert "Отчёт сохранён" in capsys.readouterr().out


def test_default_format_is_json(good_log, tmp_path):
    target = tmp_path / "r.txt"
    main(["-i", good_log, "-o", str(target)])
    assert json.loads(target.read_text(encoding="utf-8"))["lines"]["total"] == 5


def test_csv_output(good_log, tmp_path):
    target = tmp_path / "r.csv"
    assert main(["-i", good_log, "--format", "csv", "-o", str(target)]) == 0
    assert "top_error_code,AUTH_FAIL,2" in target.read_text(encoding="utf-8")


def test_missing_file(capsys):
    assert main(["-i", "/no/such.log"]) == 2
    assert "не найден" in capsys.readouterr().err


def test_empty_file(make_log, capsys):
    assert main(["-i", make_log([])]) == 0
    assert "Файл пуст" in capsys.readouterr().out


def test_only_malformed(make_log, capsys):
    assert main(["-i", make_log(["a", "b"])]) == 0
    out = capsys.readouterr().out
    assert "Корректных строк: 0" in out and "строка 2:" in out


def test_unwritable_output(good_log, tmp_path, capsys):
    assert main(["-i", good_log, "-o", str(tmp_path)]) == 2
    assert "не удалось записать" in capsys.readouterr().err


@pytest.mark.parametrize("args", [
    [],
    ["-i", "x", "--format", "csv"],
    ["-i", "x", "--from", "2026-09-02", "--to", "2026-09-01"],
    ["-i", "x", "--from", "2026-09-01", "--to", "2026-09-01"],
    ["-i", "x", "--level", "FATAL"],
    ["-i", "x", "--top", "0"],
    ["-i", "x", "--from", "yesterday"],
])
def test_bad_arguments(args):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2


def test_sample_file_end_to_end(sample_path, capsys):
    assert main(["-i", sample_path, "--top", "3"]) == 0
    out = capsys.readouterr().out
    assert "Ошибочных строк: 9" in out and "строка 1111: пустая строка" in out


def test_run_as_module():
    res = subprocess.run([sys.executable, "-m", "loganalyzer", "--version"],
                         cwd=ROOT, capture_output=True, text=True)
    assert res.returncode == 0 and "loganalyzer" in res.stdout
