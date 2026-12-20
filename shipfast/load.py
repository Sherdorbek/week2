"""T9: idempotent load into PostgreSQL."""
from __future__ import annotations

import psycopg  # noqa: F401

DDL = """
CREATE SCHEMA IF NOT EXISTS shipfast;
CREATE TABLE IF NOT EXISTS shipfast.shipments (
    shipment_id    text PRIMARY KEY,
    customer_phone text,
    carrier_code   text NOT NULL,
    origin_city    text NOT NULL,
    dest_city      text NOT NULL,
    created_at     timestamp NOT NULL,
    promised_date  date,
    weight_kg      numeric(10,3) NOT NULL,
    cost           numeric(14,2) NOT NULL,
    currency       char(3) NOT NULL,
    status         text NOT NULL,
    updated_at     timestamp NOT NULL
);
"""


def load_shipments(clean, dsn: str) -> None:
    """T9. Create the table if needed and upsert `clean` (re-running must not duplicate; older data never wins)."""
    cols = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
            "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]
    rows = clean[cols].astype(object).where(clean[cols].notna(), None).values.tolist()
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols[1:])
    sql = (f"INSERT INTO shipfast.shipments ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
           f"ON CONFLICT (shipment_id) DO UPDATE SET {sets} "
           f"WHERE EXCLUDED.updated_at > shipfast.shipments.updated_at")
    with psycopg.connect(dsn) as conn:
        conn.execute(DDL)
        conn.cursor().executemany(sql, rows)
