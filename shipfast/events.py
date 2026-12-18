import json
from pathlib import Path

import pandas as pd

from .parsing import parse_datetime


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    fields = ["event_id", "shipment_id", "type", "ts"]
    stats = dict(files=0, lines=0, bad_lines=0, duplicates=0, events=0)
    seen, rows = set(), []
    for path in sorted(Path(folder).glob("*.jsonl")):
        if not path.is_file():
            continue
        stats["files"] += 1
        with path.open(encoding="utf8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                stats["lines"] += 1
                try:
                    obj = json.loads(line)
                    if not isinstance(obj, dict) or not all(
                        isinstance(obj.get(k), str) and obj[k].strip() for k in fields
                    ):
                        raise ValueError
                    ts = parse_datetime(obj["ts"])
                except ValueError:
                    stats["bad_lines"] += 1
                    continue
                key = obj["event_id"]
                if key in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(key)
                rows.append((key, obj["shipment_id"], obj["type"], ts))
    stats["events"] = len(rows)
    frame = pd.DataFrame(rows, columns=fields)
    return frame.sort_values(["ts", "event_id"], ignore_index=True), stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    starts = dict(zip(clean.shipment_id, clean.created_at))
    first = {}
    for e in events.itertuples(index=False):
        key = e.shipment_id
        if e.type == "delivered" and key in starts and e.ts >= starts[key]:
            first[key] = min(first.get(key, e.ts), e.ts)
    rows = []
    for r in clean.sort_values("shipment_id").itertuples(index=False):
        end = None if r.status == "cancelled" else first.get(r.shipment_id)
        hours = round((end - r.created_at).total_seconds() / 3600, 2) if end else None
        timely = end.date() <= r.promised_date if end and pd.notna(r.promised_date) else None
        rows.append((r.shipment_id, end, hours, timely))
    return pd.DataFrame(rows, dtype=object,
                        columns=["shipment_id", "delivered_at", "transit_hours", "on_time"])
