"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import sys
import json
import pathlib
import pandas as pd

from .api import ApiClient
from .cleaning import clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .report import carrier_report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    data, out = pathlib.Path(a.data), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    carriers, cities = load_reference(data)
    raw = read_shipments(data / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)
    events, stats = read_events(data / "events")
    metrics = delivery_metrics(clean, events)
    api = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, api.get_rate)
    customers = api.get_all_customers()
    if a.dsn:
        from .load import load_shipments

        load_shipments(clean, a.dsn)

    fmt = lambda v, f: "" if pd.isna(v) else format(v, f)
    day, moment = "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"

    clean = clean.copy()
    clean["created_at"] = clean["created_at"].map(lambda v: fmt(v, moment))
    clean["updated_at"] = clean["updated_at"].map(lambda v: fmt(v, moment))
    clean["promised_date"] = clean["promised_date"].map(lambda v: fmt(v, day))
    clean["weight_kg"] = clean["weight_kg"].map(lambda v: fmt(v, ".3f"))
    clean["cost"] = clean["cost"].map(lambda v: fmt(v, ".2f"))
    clean.to_csv(out / "clean_shipments.csv", index=False)

    rejects.to_csv(out / "rejects.csv", index=False)

    metrics = metrics.copy()
    metrics["delivered_at"] = metrics["delivered_at"].map(lambda v: fmt(v, moment))
    metrics["transit_hours"] = metrics["transit_hours"].map(lambda v: fmt(v, ".2f"))
    metrics["on_time"] = metrics["on_time"].map({True: "true", False: "false"}).fillna("")
    metrics.to_csv(out / "delivery_metrics.csv", index=False)

    report = report.copy()
    report["on_time_rate"] = report["on_time_rate"].map(lambda v: fmt(v, ".4f"))
    report["avg_transit_hours"] = report["avg_transit_hours"].map(lambda v: fmt(v, ".2f"))
    report["revenue_usd"] = report["revenue_usd"].map(lambda v: fmt(v, ".2f"))
    report.to_csv(out / "carrier_report.csv", index=False)

    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": {k: int(v) for k, v in rejects["reason"].value_counts().items()},
        "events": stats,
        "customers": len(customers),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return 0

if __name__ == "__main__":
    sys.exit(main())
