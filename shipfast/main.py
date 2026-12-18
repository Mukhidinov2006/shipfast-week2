"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    import json
    from pathlib import Path
    from .api import ApiClient
    from .cleaning import load_reference, read_shipments, clean_shipments
    from .events import read_events, delivery_metrics
    from .report import carrier_report

    data, out = Path(a.data), Path(a.out)
    carriers, cities = load_reference(data)
    raw = read_shipments(data / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)
    events, stats = read_events(data / "events")
    metrics = delivery_metrics(clean, events)
    client = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, client.get_rate)
    summary = dict(rows_read=len(raw), clean=len(clean), rejected=len(rejects),
                   rejects_by_reason=rejects.reason.value_counts().to_dict(),
                   events=stats, customers=len(client.get_all_customers()))
    if a.dsn:
        from .load import load_shipments
        load_shipments(clean, a.dsn)

    out.mkdir(parents=True, exist_ok=True)
    clean.to_csv(out / "clean_shipments.csv", index=False, float_format="%.3f",
                 date_format="%Y-%m-%d %H:%M:%S")
    rejects.to_csv(out / "rejects.csv", index=False)
    metrics["on_time"] = metrics.on_time.map({True: "true", False: "false"})
    metrics["transit_hours"] = metrics.transit_hours.map("{:.2f}".format, na_action="ignore")
    metrics.to_csv(out / "delivery_metrics.csv", index=False)
    for col in ["on_time_rate", "avg_transit_hours", "revenue_usd"]:
        fmt = "{:.4f}" if col == "on_time_rate" else "{:.2f}"
        report[col] = report[col].map(fmt.format, na_action="ignore")
    report.to_csv(out / "carrier_report.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
