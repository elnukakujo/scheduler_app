"""Helper utilities for the scheduler app."""

from datetime import datetime, date, time, timedelta
from typing import Optional

from ..models import TaskStatus, PriorityLevel, RecurrenceFrequency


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


def format_recurrence(frequency: str, interval: int = 1, days: Optional[object] = None) -> str:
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
        day_nums: list[int] = []
        if isinstance(days, list):
            day_nums = [int(d) for d in days]
        elif isinstance(days, str) and days:
            day_nums = [int(d) for d in days.split(",") if d]
        if day_nums:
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


def normalize_recurrence_days(days: Optional[list[int]]) -> Optional[str]:
    """Normalize weekday numbers to a comma-separated string."""
    if not days:
        return None
    return ",".join(str(d) for d in sorted(set(days)))


def apply_task_defaults(payload: dict) -> dict:
    """Apply TaskSchema-like defaults for missing values."""
    data = dict(payload)
    if data.get("status") is None:
        data["status"] = "todo"
    if data.get("priority") is None:
        data["priority"] = "medium"
    if data.get("recurrence_frequency") is None:
        data["recurrence_frequency"] = "none"
    if data.get("start_date") is None:
        data["start_date"] = date.today()
    if data.get("end_date") is None:
        data["end_date"] = date.today() + timedelta(days=30)
    if data.get("recurrence_interval") is None:
        data["recurrence_interval"] = 1
    return data


def validate_task_payload(payload: dict) -> list[str]:
    """Validate task payload data against enums and time/date rules."""
    errors: list[str] = []

    title = payload.get("title")
    if title is None:
        errors.append("Title is required.")
    else:
        title_str = str(title).strip()
        if not title_str:
            errors.append("Title cannot be empty.")
        elif len(title_str) > 200:
            errors.append("Title must be at most 200 characters.")

    status = payload.get("status")
    if status is not None:
        try:
            TaskStatus(status)
        except ValueError:
            errors.append(f"Invalid status: {status}")

    priority = payload.get("priority")
    if priority is not None:
        try:
            PriorityLevel(priority)
        except ValueError:
            errors.append(f"Invalid priority: {priority}")

    recurrence = payload.get("recurrence_frequency")
    if recurrence is not None:
        try:
            RecurrenceFrequency(recurrence)
        except ValueError:
            errors.append(f"Invalid recurrence frequency: {recurrence}")

    start_time = payload.get("start_time")
    end_time = payload.get("end_time")
    if start_time and end_time and start_time >= end_time:
        errors.append("start_time must be before end_time")

    start_date = payload.get("start_date")
    end_date = payload.get("end_date")
    if start_date and end_date and start_date > end_date:
        errors.append("start_date must be on or before end_date")

    recurrence_days = payload.get("recurrence_days")
    if recurrence_days is not None:
        if isinstance(recurrence_days, str):
            day_values = [int(d) for d in recurrence_days.split(",") if d]
        else:
            day_values = list(recurrence_days)
        for d in day_values:
            if d not in range(7):
                errors.append(f"Invalid weekday number: {d}")
                break

    recurrence_interval = payload.get("recurrence_interval")
    if recurrence_interval is not None and recurrence_interval < 1:
        errors.append("Recurrence interval must be at least 1.")

    return errors


def task_to_payload(task) -> dict:
    """Convert a Task model to a payload dict for validation/updates."""
    return {
        "title": task.title,
        "description": task.description,
        "status": task.status.value if hasattr(task.status, "value") else str(task.status),
        "priority": task.priority.value if hasattr(task.priority, "value") else str(task.priority),
        "start_time": task.start_time,
        "end_time": task.end_time,
        "start_date": task.start_date,
        "end_date": task.end_date,
        "recurrence_frequency": task.recurrence_frequency.value
        if hasattr(task.recurrence_frequency, "value")
        else str(task.recurrence_frequency),
        "recurrence_interval": task.recurrence_interval,
        "recurrence_days": task.recurrence_days_list
        if hasattr(task, "recurrence_days_list")
        else task.recurrence_days,
        "parent_id": task.parent_id,
    }
