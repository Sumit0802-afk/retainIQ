"""Text formats that match frontend/src/lib/format.ts, for reports and assistant replies."""

from datetime import date


def _indian_digits(whole: int) -> str:
    """12345678 -> 1,23,45,678, as Intl.NumberFormat("en-IN") writes it."""
    digits = str(abs(whole))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return ("-" if whole < 0 else "") + digits


def _round_half_up(value: float) -> int:
    return int(value + 0.5) if value >= 0 else -int(-value + 0.5)


def format_number(value: float) -> str:
    return _indian_digits(_round_half_up(value))


def format_currency(value: float) -> str:
    """Compact rupees in Indian units: ₹4,250, ₹3.2L, ₹1.45Cr."""
    size = abs(value)
    sign = "-" if value <= -0.5 else ""
    if size >= 1e7:
        return f"{sign}₹{size / 1e7:.2f}Cr"
    if size >= 1e5:
        return f"{sign}₹{size / 1e5:.1f}L"
    return f"{sign}₹{_indian_digits(_round_half_up(size))}"


def format_percent(ratio: float, digits: int = 1) -> str:
    return f"{ratio * 100:.{digits}f}%"


def format_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b')} {d.year}"


RANGE_LABELS = {"7d": "Last 7 days", "30d": "Last 30 days", "90d": "Last 90 days", "12m": "Last 12 months"}
RISK_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}


def day_label_long(day: date) -> str:
    return f"{day.day} {day.strftime('%b')} {day.year}"
