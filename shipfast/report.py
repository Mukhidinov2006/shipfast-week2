"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    from decimal import Decimal
    from collections import defaultdict

    groups = defaultdict(list)
    for r in clean.itertuples(index=False):
        if r.status != "cancelled":
            groups[r.carrier_code].append(r)
    by_id = {m.shipment_id: m for m in metrics.itertuples(index=False)}
    rows = []
    for carrier in sorted(carriers, key=lambda c: c["code"]):
        code = carrier["code"]
        shipments = groups[code]
        delivered = known = timely = 0
        hours = revenue = Decimal(0)
        for r in shipments:
            rate = get_rate(r.created_at.date(), r.currency)
            revenue += Decimal(str(r.cost)) / Decimal(str(rate))
            m = by_id[r.shipment_id]
            if pd.notna(m.delivered_at):
                delivered += 1
                hours += Decimal(str(m.transit_hours))
            if pd.notna(m.on_time):
                known += 1
                timely += int(m.on_time)
        rows.append((code, carrier["name"], len(shipments), delivered,
                     round(timely / known, 4) if known else None,
                     float(round(hours / delivered, 2)) if delivered else None,
                     float(round(revenue, 2))))
    return pd.DataFrame(rows, dtype=object, columns=[
        "carrier_code", "carrier_name", "shipments", "delivered",
        "on_time_rate", "avg_transit_hours", "revenue_usd"])
