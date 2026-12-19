"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight  # noqa: F401

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    codes = {c["code"].strip().upper() for c in carriers}
    names = {}
    for name, aliases in cities.items():
        for a in [name, *aliases]:
            names[a.strip().casefold()] = name
    valid = {"created", "in_transit", "delivered", "cancelled", "lost"}

    rej, best = [], {}
    for n, r in enumerate(raw.to_dict("records"), 1):
        sid = r["shipment_id"].strip()
        if sid == "":
            rej.append((n, "", "MISSING_ID"))
            continue
        upd = parse_datetime(r["updated_at"])
        if sid not in best or upd >= best[sid][0]:
            best[sid] = (upd, n, r)

    rows = []
    for sid, (upd, n, r) in best.items():
        try:
            created = parse_datetime(r["created_at"])
            promised = parse_date(r["promised_date"])
            bad_date = created is None
        except ValueError:
            bad_date = True
        try:
            weight = parse_weight(r["weight_kg"])
        except ValueError:
            weight = None
        try:
            cost = parse_amount(r["cost"])
        except ValueError:
            cost = None
        code = r["carrier_code"].strip().upper()
        origin = names.get(r["origin_city"].strip().casefold())
        dest = names.get(r["dest_city"].strip().casefold())
        status = r["status"].strip().lower().replace("-", "_").replace(" ", "_")
        if status == "canceled":
            status = "cancelled"

        if bad_date:
            reason = "BAD_DATE"
        elif weight is None or weight <= 0:
            reason = "BAD_WEIGHT"
        elif cost is None or cost <= 0:
            reason = "BAD_COST"
        elif code not in codes:
            reason = "UNKNOWN_CARRIER"
        elif origin is None or dest is None:
            reason = "UNKNOWN_CITY"
        elif status not in valid:
            reason = "BAD_STATUS"
        else:
            rows.append({
                "shipment_id": sid,
                "customer_phone": normalize_phone(r["customer_phone"]),
                "carrier_code": code,
                "origin_city": origin,
                "dest_city": dest,
                "created_at": created,
                "promised_date": promised,
                "weight_kg": weight,
                "cost": cost,
                "currency": r["currency"].strip().upper(),
                "status": status,
                "updated_at": upd,
            })
            continue
        rej.append((n, sid, reason))

    clean = pd.DataFrame(rows, columns=CLEAN_COLUMNS).sort_values("shipment_id").reset_index(drop=True)
    clean["customer_phone"] = clean["customer_phone"].astype(object).where(clean["customer_phone"].notna(), None)
    rejects = pd.DataFrame(rej, columns=["row", "shipment_id", "reason"]).astype({"row": int})
    return clean, rejects.sort_values("row").reset_index(drop=True)
