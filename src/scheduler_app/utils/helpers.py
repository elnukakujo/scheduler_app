"""Helper utilities for the scheduler app."""

from datetime import datetime, date, time
from typing import Optional


WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAY_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def parse_datetime(date_str: str) -> Optional[datetime]:
    """
    Parse a date/datetime string into a datetime object.
    
    Supports formats:
        - YYYY-MM-DD
        - YYYY-MM-DD HH:MM
        - YYYY-MM-DDTHH:MM
        - MM/DD/YYYY
        - MM/DD/YYYY HH:MM
    
    Returns:
        datetime object or None if parsing fails
    """
    date_str = date_str.strip()
    if not date_str:
        return None

    formats = [
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    return None


def parse_date(date_str: str) -> Optional[date]:
    """Parse a date string (YYYY-MM-DD or MM/DD/YYYY) into a date object."""
    date_str = date_str.strip()
    if not date_str:
        return None

    formats = ["%Y-%m-%d", "%m/%d/%Y"]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None


def parse_time(time_str: str) -> Optional[time]:
    """Parse a time string (HH:MM or H:MM) into a time object."""
    time_str = time_str.strip()
    if not time_str:
        return None

    formats = ["%H:%M", "%I:%M %p", "%I:%M%p"]
    for fmt in formats:
        try:
            return datetime.strptime(time_str, fmt).time()
        except ValueError:
            continue
    return None


def format_time(t: Optional[time]) -> str:
    """Format a time object for display."""
    if t is None:
        return "—"
    return t.strftime("%H:%M")


def format_date_obj(d: Optional[date]) -> str:
    """Format a date object for display."""
    if d is None:
        return "—"
    return d.strftime("%Y-%m-%d")


def format_recurrence(frequency: str, interval: int = 1, days: Optional[str] = None) -> str:
    """Format recurrence info as a human-readable string."""
    if frequency == "none" or not frequency:
        return "One-time"

    prefix = ""
    if interval > 1:
        prefix = f"Every {interval} "
    else:
        prefix = "Every "

    if frequency == "daily":
        return f"{prefix}day{'s' if interval > 1 else ''}"
    elif frequency == "weekly":
        day_str = ""
        if days:
            day_nums = [int(d) for d in days.split(",")]
            day_str = ", ".join(WEEKDAY_NAMES[d] for d in day_nums if 0 <= d < 7)
            return f"{prefix}week — {day_str}"
        return f"{prefix}week"
    elif frequency == "monthly":
        return f"{prefix}month{'s' if interval > 1 else ''}"
    elif frequency == "yearly":
        return f"{prefix}year{'s' if interval > 1 else ''}"
    return frequency


def weekday_nums_to_names(nums: list[int]) -> list[str]:
    """Convert weekday numbers [0,2,6] to names ['Mon','Wed','Sun']."""
    return [WEEKDAY_NAMES[n] for n in nums if 0 <= n < 7]


def validate_hex_color(color: str) -> bool:
    """Validate a hex color string like #AABBCC."""
    if not color.startswith("#"):
        return False
    hex_part = color[1:]
    if len(hex_part) not in (3, 6):
        return False
    try:
        int(hex_part, 16)
        return True
    except ValueError:
        return False


def truncate(text: str, length: int = 50) -> str:
    """Truncate text to a maximum length with ellipsis."""
    if not text:
        return ""
    if len(text) <= length:
        return text
    return text[: length - 1] + "…"
