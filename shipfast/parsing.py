import datetime as dt
import re
from decimal import Decimal, InvalidOperation

LOCAL = dt.timezone(dt.timedelta(hours=5))


def parse_amount(value) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, (int, Decimal)):
        if isinstance(value, Decimal) and (not value.is_finite() or value.as_tuple().exponent < -2):
            raise ValueError(value)
        return Decimal(value).quantize(Decimal("0.01"))
    if not isinstance(value, str):
        raise ValueError(value)
    if value.strip().lower() in {"", "-", "na", "n/a", "null", "none"}:
        return None
    s = re.sub(r"\s|\$|so'm|som|uzs|usd|kzt", "", value, flags=re.I)
    sign = "-" if s.startswith("-") else ""
    s = s.removeprefix("-")
    fraction = "00"
    if "." in s and "," in s:
        sep = s[max(s.rfind("."), s.rfind(","))]
        if s.count(sep) != 1:
            raise ValueError(value)
        s, fraction = s.split(sep)
    elif re.fullmatch(r"\d+[.,]\d{1,2}", s):
        s, fraction = re.split("[.,]", s)
    if not re.fullmatch(r"\d+|\d{1,3}(?:[.,]\d{3})+", s) or not re.fullmatch(r"\d{1,2}", fraction):
        raise ValueError(value)
    return Decimal(sign + s.replace(".", "").replace(",", "") + "." + fraction.ljust(2, "0"))


def parse_date(value) -> dt.date | None:
    s = "" if value is None else str(value).strip()
    if not s:
        return None
    for pattern, fmt in [(r"\d{4}-\d\d-\d\d", "%Y-%m-%d"),
                         (r"\d\d\.\d\d\.\d{4}", "%d.%m.%Y"),
                         (r"\d\d/\d\d/\d{4}", "%m/%d/%Y")]:
        if re.fullmatch(pattern, s):
            return dt.datetime.strptime(s, fmt).date()
    raise ValueError(s)


def parse_datetime(value) -> dt.datetime | None:
    s = "" if value is None else str(value).strip()
    if not s:
        return None
    if re.fullmatch(r"\d{9,11}", s):
        return dt.datetime.fromtimestamp(int(s), LOCAL).replace(tzinfo=None)
    m = re.fullmatch(r"(.{10})([ T])(\d\d:\d\d(?::\d\d)?)(Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)?", s)
    if not m or (m[2] == "T" and "-" not in m[1]):
        raise ValueError(s)
    day = parse_date(m[1])
    clock = dt.time.fromisoformat(m[3] + (m[4] or "").replace("Z", "+00:00"))
    stamp = dt.datetime.combine(day, clock)
    return stamp.astimezone(LOCAL).replace(tzinfo=None) if stamp.tzinfo else stamp


def parse_weight(value) -> float | None:
    s = "" if value is None else str(value).strip()
    if not s:
        return None
    m = re.fullmatch(r"([+-]?\d+(?:[.,]\d+)?)\s*(kg|g)?", s.lower())
    if not m:
        raise ValueError(s)
    return round(float(m[1].replace(",", ".")) / (1000 if m[2] == "g" else 1), 3)


def normalize_phone(value) -> str | None:
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    if len(digits) == 9 or (len(digits) == 10 and digits.startswith("8")):
        return "+998" + digits[-9:]
    return None
