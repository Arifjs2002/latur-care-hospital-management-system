"""
formatters.py
-------------
Display helpers: Indian Rupee formatting, dates, times and ages.
"""

from datetime import date, datetime

RUPEE = "₹"


def indian_number_format(amount, decimals=2) -> str:
    """1234567.5 -> '12,34,567.50'  (Indian lakh/crore digit grouping)."""
    amount = float(amount or 0)
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    whole, fraction = f"{amount:.{decimals}f}".split(".") if decimals else (f"{amount:.0f}", "")
    if len(whole) > 3:
        last_three = whole[-3:]
        rest = whole[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        whole = ",".join(groups + [last_three])
    return f"{sign}{whole}" + (f".{fraction}" if decimals else "")


def format_inr(amount, decimals=2) -> str:
    """1234567.5 -> '₹12,34,567.50'"""
    return f"{RUPEE}{indian_number_format(amount, decimals)}"


def format_date(iso_date) -> str:
    """'2026-12-08' -> '08 Dec 2026' (returns input unchanged if invalid)."""
    if not iso_date:
        return ""
    try:
        return datetime.strptime(str(iso_date)[:10], "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return str(iso_date)


def format_time(hhmm) -> str:
    """'14:30' -> '02:30 PM'"""
    if not hhmm:
        return ""
    try:
        return datetime.strptime(str(hhmm), "%H:%M").strftime("%I:%M %p")
    except ValueError:
        return str(hhmm)


def calculate_age(date_of_birth, today=None) -> int:
    if not date_of_birth:
        return 0
    today = today or date.today()
    dob = datetime.strptime(str(date_of_birth)[:10], "%Y-%m-%d").date()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def today_iso() -> str:
    return date.today().isoformat()


def now_display() -> str:
    return datetime.now().strftime("%A, %d %B %Y  |  %I:%M %p")
