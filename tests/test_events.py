import datetime as dt

import pandas as pd

from shipfast.events import delivery_metrics, read_events


def test_read_events(tmp_path):
    (tmp_path / "b.jsonl").write_text(
        '{"event_id": "E1", "shipment_id": "S1", "type": "delivered", "ts": "2026-11-03T09:00:00Z"}\n'
        "\n"
        '{"event_id": "E2", "shipment_id": "S1", "type": "delivered", "ts": "2026-11-03T09:00:00+03:00"}\n'
    )
    (tmp_path / "a.jsonl").write_text(
        '{"event_id": "E1", "shipment_id": "S9", "type": "picked_up", "ts": "2026-11-03T01:00:00+05:00"}\n'
        '{"event_id": "E3", "shipment_id": "S1", "type": "picked_up", "ts": "2026-11-0\n'
        "[1, 2]\n"
        '{"event_id": "E4", "shipment_id": "", "type": "picked_up", "ts": "2026-11-03T01:00:00Z"}\n'
        '{"event_id": "E5", "shipment_id": "S1", "type": "picked_up", "ts": "not a time"}\n'
    )
    (tmp_path / "notes.txt").write_text("ignore me")
    events, stats = read_events(tmp_path)
    assert stats == {"files": 2, "lines": 7, "bad_lines": 4, "duplicates": 1, "events": 2}
    assert events["event_id"].tolist() == ["E1", "E2"]
    assert events["shipment_id"].tolist() == ["S9", "S1"]
    assert events["ts"].tolist() == [dt.datetime(2026, 11, 3, 1, 0), dt.datetime(2026, 11, 3, 11, 0)]


def test_delivery_metrics():
    day = lambda h, m=0: dt.datetime(2026, 11, 3, h, m)
    clean = pd.DataFrame([
        ("A", day(10), dt.date(2026, 11, 3), "in_transit"),
        ("B", day(10), dt.date(2026, 11, 2), "delivered"),
        ("C", day(10), None, "delivered"),
        ("D", day(10), dt.date(2026, 11, 3), "cancelled"),
        ("E", day(10), dt.date(2026, 11, 3), "delivered"),
    ], columns=["shipment_id", "created_at", "promised_date", "status"])
    events = pd.DataFrame([
        ("e1", "A", "delivered", day(20, 30)), ("e2", "A", "delivered", day(15)), ("e3", "A", "delivered", day(9)),
        ("e4", "B", "delivered", day(12)),
        ("e5", "C", "delivered", day(12, 20)),
        ("e6", "D", "delivered", day(12)),
        ("e7", "E", "delivered", day(8)),
    ], columns=["event_id", "shipment_id", "type", "ts"])
    m = delivery_metrics(clean, events)
    assert m["shipment_id"].tolist() == ["A", "B", "C", "D", "E"]
    assert m.loc[0, "delivered_at"] == day(15)
    assert m.loc[0, "transit_hours"] == 5.0
    assert m.loc[0, "on_time"] == True
    assert m.loc[1, "on_time"] == False
    assert m.loc[2, "transit_hours"] == 2.33
    assert m.loc[2, "on_time"] is None
    assert m["delivered_at"].isna().tolist() == [False, False, False, True, True]
