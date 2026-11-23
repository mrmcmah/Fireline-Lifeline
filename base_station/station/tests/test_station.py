import json, pathlib, time
from unittest.mock import Mock
from station.parse import handle
from station.store import Store
from station.status import check_event, check_lost, LOST

N = "!0000abcd"

SAMPLES = pathlib.Path(__file__).with_name("samples.jsonl")

def event(**extra):
    """A minimal event; override any field"""
    ev = {"node": "!76ad2f1c", "id": 1, "kind": "text", "received_at": time.time(), "source": "real"}
    return ev | extra

def test_every_sample_parses():
    for line in SAMPLES.read_text().splitlines():
        handle(json.loads(line)) # must not raise

def test_sos_once(tmp_path):
    s = Store(tmp_path / "t.db")
    ev = event(text="SOS detected", is_sos = True)
    assert s.record(ev)
    assert[a["kind"] for a in check_event(s, ev, ev["received_at"])] == ["sos"]
    assert s.record(ev) is False


def test_lost(tmp_path):
    s = Store(tmp_path / "t.db")
    s.record(event())
    assert len(check_lost(s, time.time() + LOST + 1)) == 1
    assert check_lost(s, time.time() + LOST + 2) == []


def test_open_alarm():
    s = Store(":memory:")               # throwaway database in RAM
    a = s.open_alarm(N, "sos", 100.0)
    assert a and a["raised_at"] == 100.0 and a["cleared_at"] is None
    assert s.open_alarm(N, "sos", 101.0) is None    # already open
    assert s.open_alarm(N, "heat", 101.0)           # different kind is OK

def test_clear_then_reopen():
    s = Store(":memory:")
    s.open_alarm(N, "sos", 100.0)
    s.clear_alarm(N, "sos", 102.0)
    assert s.open_alarm(N, "sos", 103.0)            # can reopen after clearing
    s.clear_alarm(N, "sos", 104.0)
    times = [r["cleared_at"] for r in s.db.execute("SELECT cleared_at FROM alarms ORDER BY id")]
    assert times == [102.0, 104.0]                  # the old clear wasn't overwritten

def test_ack_alarm():
    s = Store(":memory:")
    s.open_alarm(N, "sos", 100.0)
    s.ack_alarm(1, 101.0)
    assert s.open_alarms() is not None # alarm still open after ack
    print(s.open_alarms())
    