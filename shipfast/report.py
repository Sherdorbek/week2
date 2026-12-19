"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    df = clean.merge(metrics, on="shipment_id")
    df = df[df["status"] != "cancelled"]
    rows = []
    for c in sorted(carriers, key=lambda c: c["code"]):
        d = df[df["carrier_code"] == c["code"]]
        known = d["on_time"].dropna().astype(bool)
        hours = d["transit_hours"].dropna()
        rate = round(float(known.mean()), 4) if len(known) else None
        avg = round(float(hours.mean()), 2) if len(hours) else None
        usd = sum(float(r.cost) / get_rate(r.created_at.date(), r.currency) for r in d.itertuples())
        rows.append((c["code"], c["name"], len(d), int(d["delivered_at"].notna().sum()), rate, avg,
                     round(float(usd), 2)))
    return pd.DataFrame(rows, columns=REPORT_COLUMNS)
