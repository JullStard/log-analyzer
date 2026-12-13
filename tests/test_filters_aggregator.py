from datetime import datetime, timezone

from loganalyzer.aggregator import aggregate
from loganalyzer.filters import EventFilter
from loganalyzer.parser import LogEvent, iter_records

UTC = timezone.utc


def ev(ts, level="INFO", source="a", code="C"):
    return LogEvent(ts, level, source, code, "m")


T = datetime(2026, 9, 1, 12, 0, tzinfo=UTC)


def test_no_filter_matches_all():
    assert EventFilter().matches(ev(T))


def test_start_inclusive_end_exclusive():
    f = EventFilter(start=T, end=datetime(2026, 9, 1, 13, 0, tzinfo=UTC))
    assert f.matches(ev(T))
    assert not f.matches(ev(datetime(2026, 9, 1, 11, 59, 59, tzinfo=UTC)))
    assert not f.matches(ev(datetime(2026, 9, 1, 13, 0, tzinfo=UTC)))
    assert f.matches(ev(datetime(2026, 9, 1, 12, 59, 59, tzinfo=UTC)))


def test_level_and_source():
    f = EventFilter(levels=frozenset({"ERROR", "WARN"}), source="a")
    assert f.matches(ev(T, "ERROR"))
    assert not f.matches(ev(T, "INFO"))
    assert not f.matches(ev(T, "ERROR", source="b"))


def test_combined_filters(good_log):
    f = EventFilter(start=datetime(2026, 9, 1, tzinfo=UTC), end=datetime(2026, 9, 2, tzinfo=UTC),
                    levels=frozenset({"ERROR"}), source="orders-api")
    r = aggregate(iter_records(good_log), f)
    assert r.matched_events == 1
    assert r.top_error_codes == [("ORDER_REJECTED", 1)]


def test_counts_and_order(good_log):
    r = aggregate(iter_records(good_log), EventFilter())
    assert (r.total_lines, r.valid_lines, r.malformed_lines, r.matched_events) == (5, 5, 0, 5)
    assert dict(r.levels) == {"TRACE": 0, "DEBUG": 0, "INFO": 1, "WARN": 1, "ERROR": 3}
    assert [n for n, _ in r.levels] == ["TRACE", "DEBUG", "INFO", "WARN", "ERROR"]
    assert r.sources == [("auth-api", 3), ("orders-api", 2)]
    assert r.top_error_codes == [("AUTH_FAIL", 2), ("ORDER_REJECTED", 1)]


def test_top_n_limits(good_log):
    assert len(aggregate(iter_records(good_log), EventFilter(), top=1).top_error_codes) == 1


def test_top_ties_sorted_by_name(make_log):
    lines = [f"2026-09-01T10:00:0{i}Z | ERROR | s | CODE_{c} | m" for i, c in enumerate("BCA")]
    r = aggregate(iter_records(make_log(lines)), EventFilter(), top=3)
    assert [c for c, _ in r.top_error_codes] == ["CODE_A", "CODE_B", "CODE_C"]


def test_malformed_counted_and_capped(make_log):
    lines = ["bad"] * 30 + ["2026-09-01T10:00:00Z | INFO | s | C | m"]
    r = aggregate(iter_records(make_log(lines)), EventFilter(), max_errors=5)
    assert r.malformed_lines == 30 and len(r.malformed) == 5
    assert r.malformed[0] == (1, "ожидалось 5 полей, получено 1")
    assert r.valid_lines == 1


def test_only_malformed(make_log):
    r = aggregate(iter_records(make_log(["x", "y | z"])), EventFilter())
    assert (r.valid_lines, r.matched_events, r.sources, r.top_error_codes) == (0, 0, [], [])
    assert r.malformed_lines == 2


def test_empty_file(make_log):
    r = aggregate(iter_records(make_log([])), EventFilter())
    assert r.total_lines == 0 and r.matched_events == 0


def test_deterministic(sample_path):
    a = aggregate(iter_records(sample_path), EventFilter())
    b = aggregate(iter_records(sample_path), EventFilter())
    assert a == b


def test_sample_file_totals(sample_path):
    r = aggregate(iter_records(sample_path), EventFilter())
    assert r.valid_lines == 1200 and r.malformed_lines == 9 and r.total_lines == 1209
    assert sum(c for _, c in r.levels) == 1200 and sum(c for _, c in r.sources) == 1200
    assert sorted(n for n, _ in r.malformed) == [36, 161, 281, 411, 551, 691, 831, 971, 1111]
