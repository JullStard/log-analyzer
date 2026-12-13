import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SAMPLE = os.path.join(ROOT, "data", "logs_events_sample.log")

GOOD = [
    "2026-09-01T10:00:00Z | ERROR | auth-api | AUTH_FAIL | bad password",
    "2026-09-01T11:00:00Z | INFO | orders-api | ORDER_OK | created",
    "2026-09-01T12:00:00Z | ERROR | orders-api | ORDER_REJECTED | stock",
    "2026-09-02T00:00:00Z | WARN | auth-api | AUTH_SLOW | slow",
    "2026-09-02T01:00:00Z | ERROR | auth-api | AUTH_FAIL | bad password",
]


@pytest.fixture
def make_log(tmp_path):
    def _make(lines, name="test.log"):
        path = tmp_path / name
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return str(path)
    return _make


@pytest.fixture
def good_log(make_log):
    return make_log(GOOD)


@pytest.fixture
def sample_path():
    return SAMPLE
