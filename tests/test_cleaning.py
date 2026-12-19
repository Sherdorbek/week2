import datetime as dt
from decimal import Decimal

import pandas as pd

from shipfast.cleaning import CLEAN_COLUMNS, clean_shipments

CARRIERS = [{"code": "SWF"}, {"code": "ORZ"}]
CITIES = {"Tashkent": ["toshkent", "ташкент"], "Bukhara": ["бухара"]}


def make(*rows):
    base = dict(shipment_id="A1", customer_phone="90-123-45-67", carrier_code=" swf ", origin_city="ТАШКЕНТ",
                dest_city=" bukhara ", created_at="03.11.2026 14:22", promised_date="", weight_kg="1500g",
                cost="1 250,50", currency=" uzs ", status="Canceled", updated_at="2026-11-03 10:00:00")
    return pd.DataFrame([{**base, **r} for r in rows], columns=CLEAN_COLUMNS, dtype=str)


def test_versions_and_reject_order():
    raw = make(
        {},
        {"updated_at": "2026-11-04 10:00:00", "cost": "n/a"},
        {"shipment_id": "  "},
        {"shipment_id": "B2", "status": "x"},
        {"shipment_id": "B2", "status": "IN-TRANSIT"},
        {"shipment_id": "C3", "created_at": "", "weight_kg": "0"},
        {"shipment_id": "D4", "weight_kg": "0", "carrier_code": "zzz"},
    )
    clean, rejects = clean_shipments(raw, CARRIERS, CITIES)
    assert rejects.values.tolist() == [
        [2, "A1", "BAD_COST"], [3, "", "MISSING_ID"], [6, "C3", "BAD_DATE"], [7, "D4", "BAD_WEIGHT"]]
    assert clean["shipment_id"].tolist() == ["B2"]
    assert clean.loc[0, "status"] == "in_transit"


def test_clean_values():
    raw = make({"customer_phone": "n/a", "promised_date": "11/05/2026", "status": " In-Transit "})
    clean, rejects = clean_shipments(raw, CARRIERS, CITIES)
    row = clean.iloc[0]
    assert len(rejects) == 0
    assert list(clean.columns) == CLEAN_COLUMNS
    assert row["customer_phone"] is None
    assert row["carrier_code"] == "SWF"
    assert (row["origin_city"], row["dest_city"]) == ("Tashkent", "Bukhara")
    assert row["created_at"] == dt.datetime(2026, 11, 3, 14, 22)
    assert row["promised_date"] == dt.date(2026, 11, 5)
    assert row["weight_kg"] == 1.5
    assert row["cost"] == Decimal("1250.50")
    assert row["currency"] == "UZS"
    assert row["status"] == "in_transit"
