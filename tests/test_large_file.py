import tracemalloc

from loganalyzer.aggregator import aggregate
from loganalyzer.filters import EventFilter
from loganalyzer.parser import iter_records

LEVELS = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]
ROWS = 100_000


def test_large_file_streaming(tmp_path):
    path = tmp_path / "big.log"
    with open(path, "w", encoding="utf-8") as f:
        for i in range(ROWS):
            if i % 1000 == 999:
                f.write("broken line\n")
                continue
            f.write(f"2026-09-01T00:00:00Z | {LEVELS[i % 5]} | src-{i % 7} | CODE_{i % 11} | message {i}\n")
    size = path.stat().st_size

    tracemalloc.start()
    report = aggregate(iter_records(str(path)), EventFilter())
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert report.total_lines == ROWS
    assert report.malformed_lines == ROWS // 1000
    assert report.valid_lines == ROWS - ROWS // 1000
    assert sum(c for _, c in report.levels) == report.valid_lines
    assert peak < size / 5, f"пик памяти {peak} слишком велик для файла {size}"
