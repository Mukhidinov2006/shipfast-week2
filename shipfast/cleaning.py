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
    names = {alias.strip().casefold(): city for city, aliases in cities.items()
             for alias in [city, *aliases]}
    latest, good, bad = {}, [], []
    for n, r in enumerate(raw.itertuples(index=False), 1):
        key = r.shipment_id.strip()
        if not key:
            bad.append((n, "", "MISSING_ID"))
        # Fixed-width ISO strings sort chronologically. Equal times favor later rows.
        elif key not in latest or r.updated_at >= latest[key][1].updated_at:
            latest[key] = n, r

    for key in sorted(latest):
        n, r = latest[key]
        try:
            reason = "BAD_DATE"
            created = parse_datetime(r.created_at)
            promised = parse_date(r.promised_date)
            if created is None:
                raise ValueError
            reason = "BAD_WEIGHT"
            weight = parse_weight(r.weight_kg)
            if not weight or weight <= 0:
                raise ValueError
            reason = "BAD_COST"
            cost = parse_amount(r.cost)
            if not cost or cost <= 0:
                raise ValueError
        except ValueError:
            bad.append((n, key, reason))
            continue
        code = r.carrier_code.strip().upper()
        origin = names.get(r.origin_city.strip().casefold())
        dest = names.get(r.dest_city.strip().casefold())
        status = r.status.strip().lower().replace("-", "_").replace(" ", "_")
        if status == "canceled":
            status = "cancelled"
        if code not in codes:
            bad.append((n, key, "UNKNOWN_CARRIER"))
        elif not origin or not dest:
            bad.append((n, key, "UNKNOWN_CITY"))
        elif status not in {"created", "in_transit", "delivered", "cancelled", "lost"}:
            bad.append((n, key, "BAD_STATUS"))
        else:
            good.append((key, normalize_phone(r.customer_phone), code, origin, dest,
                         created, promised, weight, cost, r.currency.strip().upper(),
                         status, parse_datetime(r.updated_at)))
    return (pd.DataFrame(good, columns=CLEAN_COLUMNS),
            pd.DataFrame(sorted(bad), columns=["row", "shipment_id", "reason"]))
