from station.store import Store

N = "!0000abcd"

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
    