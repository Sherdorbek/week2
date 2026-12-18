"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

TASHKENT = dt.timezone(dt.timedelta(hours=5))
UTC = dt.timezone.utc
CENTS = Decimal("0.01")  


# Money
EMPTY_WORDS = {"", "-", "n/a", "na", "null", "none"}
CURRENCY_TOKENS = re.compile(r"so'm|som|uzs|usd|kzt|\$", re.IGNORECASE)
ANY_SPACE = re.compile(r"[\s\u00a0\u202f\u2009]+")


def parse_amount(value) -> Decimal | None:
    """T1. A money string (or int/Decimal) -> Decimal with exactly 2 decimals, None if empty, ValueError if invalid."""
    if value is None:
        return None

    if isinstance(value, (int, Decimal)) and not isinstance(value, bool):
        amount = Decimal(value).quantize(Decimal("0.01"))
        if amount != value:
            raise ValueError(f"more than 2 decimals: {value}")
        return amount
    if not isinstance(value, str):
        raise ValueError(f"not an amount: {value!r}")

    text = re.sub(r"\s", "", value)
    if text.lower() in ("", "-", "n/a", "na", "null", "none"):
        return None

    text = re.sub(r"so'm|som|uzs|usd|kzt|\$", "", text, flags=re.IGNORECASE)
    negative = text.startswith("-")
    if negative:
        text = text[1:]
    if not re.fullmatch(r"[0-9.,]+", text):
        raise ValueError(f"not an amount: {value!r}")

    dots, commas = text.count("."), text.count(",")
    decimal_sep = None
    if dots and commas:
        decimal_sep = "." if text.rfind(".") > text.rfind(",") else ","   
    elif dots + commas == 1:
        sep = "." if dots else ","
        if len(text.split(sep)[1]) in (1, 2):                              
            decimal_sep = sep

    whole, _, decimals = text.partition(decimal_sep) if decimal_sep else (text, "", "")

    if not re.fullmatch(r"[0-9]+|[0-9]{1,3}([.,])[0-9]{3}(\1[0-9]{3})*", whole):
        raise ValueError(f"Bad number: {value!r}")
    if len(decimals) > 2 or (decimals and not decimals.isdigit()):
        raise ValueError(f"Bad deciml: {value!r}")

    amount = Decimal(re.sub(r"[.,]", "", whole) + "." + decimals.ljust(2, "0"))
    return -amount if negative else amount


def parse_datetime(value) -> dt.datetime | None:
    """T2. Any supported timestamp -> NAIVE datetime in Tashkent local time (UTC+5). None if empty."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None

    tashkent = dt.timezone(dt.timedelta(hours=5))

    if re.fullmatch(r"[0-9]{9,11}", text):
        return dt.datetime.fromtimestamp(int(text), tashkent).replace(tzinfo=None)

    zone = re.search(r"(Z|[+-][0-9]{2}:[0-9]{2})$", text)
    if zone:
        text = text[:zone.start()]

    text = text.replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M",
                "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M"):
        try:
            result = dt.datetime.strptime(text, fmt)
            break
        except ValueError:
            pass
    else:
        raise ValueError(f"not datetime: {value!r}")

    if zone:
        zone_info = dt.datetime.strptime(zone[1], "%z").tzinfo
        result = result.replace(tzinfo=zone_info).astimezone(tashkent).replace(tzinfo=None)
    return result

def parse_date(value) -> dt.date | None:
    """T2. YYYY-MM-DD, DD.MM.YYYY or MM/DD/YYYY -> date. None if empty."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None

    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"not a date: {value!r}")

def parse_weight(value) -> float | None:
    """T3. '1.5', '1,5', '2.25 kg', '1500g' -> kilograms rounded to 3 decimals. None if empty."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None

    match = re.fullmatch(r"(-?[0-9]+(?:[.,][0-9]+)?)\s*(kg|g)?", text, flags=re.IGNORECASE)
    if not match:
        raise ValueError(f"wrong number: {value!r}")

    weight = Decimal(match[1].replace(",", "."))
    if (match[2] or "kg").lower() == "g":
        weight = weight / 1000
    return round(float(weight), 3)

def normalize_phone(value) -> str | None:
    """T3. Any Uzbek phone spelling -> '+998XXXXXXXXX', or None if it isn't a valid Uzbek number."""
    if value is None:
        return None

    digits = re.sub(r"[^0-9]", "", str(value))
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    if len(digits) == 9:
        return "+998" + digits
    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[-9:]
    return None
