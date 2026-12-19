"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import pandas as pd
import json
import pathlib

# from parsing.py
from .parsing import parse_datetime

def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    files = sorted(pathlib.Path(folder).glob("*.jsonl"))
    rows, seen = [], set()
    lines = bad = dups = 0
    for f in files:
        with f.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip() == "":
                    continue
                lines += 1
                try:
                    e = json.loads(line)
                    ts = parse_datetime(e["ts"])
                    ok = ts is not None and all(
                        e[k] and str(e[k]).strip() for k in ("event_id", "shipment_id", "type", "ts"))
                except (ValueError, KeyError, TypeError):
                    ok = False
                if not ok:
                    bad += 1
                elif e["event_id"] in seen:
                    dups += 1
                else:
                    seen.add(e["event_id"])
                    rows.append((e["event_id"], e["shipment_id"], e["type"], ts))

    events = pd.DataFrame(rows, columns=["event_id", "shipment_id", "type", "ts"])
    events = events.sort_values(["ts", "event_id"]).reset_index(drop=True)
    stats = {"files": len(files), "lines": lines, "bad_lines": bad, "duplicates": dups, "events": len(events)}
    return events, stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    done = events[events["type"] == "delivered"]
    times = {k: g["ts"].tolist() for k, g in done.groupby("shipment_id")}
    rows = []
    for r in clean.sort_values("shipment_id").itertuples():
        ts = [t for t in times.get(r.shipment_id, []) if t >= r.created_at]
        d = min(ts) if ts and r.status != "cancelled" else None
        hours = on_time = None
        if d is not None:
            hours = round((d - r.created_at).total_seconds() / 3600, 2)
            if not pd.isna(r.promised_date):
                on_time = d.date() <= r.promised_date
        rows.append((r.shipment_id, d, hours, on_time))
    return pd.DataFrame(rows, columns=["shipment_id", "delivered_at", "transit_hours", "on_time"])
