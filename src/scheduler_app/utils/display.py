"""Rich console display utilities for the scheduler CLI."""

from datetime import datetime, date, time
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.theme import Theme
from rich import box

from .helpers import format_time, format_date_obj, format_recurrence

# ── Theme ──────────────────────────────────────────────────────────────
custom_theme = Theme({
    "info": "cyan",
    "success": "bold green",
    "warning": "bold yellow",
    "error": "bold red",
    "title": "bold magenta",
    "subtitle": "dim cyan",
    "high": "bold red",
    "medium": "bold yellow",
    "low": "bold green",
    "todo": "bold cyan",
    "in_progress": "bold yellow",
    "completed": "dim green",
    "scheduled": "bold cyan",
    "cancelled": "dim red",
    "tag": "bold blue",
    "muted": "dim white",
})

console = Console(theme=custom_theme)


# ── Status / Priority Styling ──────────────────────────────────────────
PRIORITY_STYLES = {
    "high": ("🔴", "high"),
    "medium": ("🟡", "medium"),
    "low": ("🟢", "low"),
}

STATUS_STYLES = {
    "todo": ("📋", "todo"),
    "in_progress": ("🔧", "in_progress"),
    "completed": ("✅", "completed"),
}

EVENT_STATUS_STYLES = {
    "scheduled": ("🕐", "scheduled"),
    "completed": ("✅", "completed"),
    "cancelled": ("❌", "cancelled"),
}


def format_priority(priority_value: str) -> Text:
    """Format a priority level with icon and color."""
    icon, style = PRIORITY_STYLES.get(priority_value, ("⚪", "muted"))
    return Text(f"{icon} {priority_value.upper()}", style=style)


def format_status(status_value: str) -> Text:
    """Format a status with icon and color."""
    icon, style = STATUS_STYLES.get(status_value, ("❓", "muted"))
    label = status_value.replace("_", " ").upper()
    return Text(f"{icon} {label}", style=style)


def format_event_status(status_value: str) -> Text:
    """Format an event status with icon and color."""
    icon, style = EVENT_STATUS_STYLES.get(status_value, ("❓", "muted"))
    return Text(f"{icon} {status_value.upper()}", style=style)


def format_datetime_display(dt: Optional[datetime]) -> str:
    """Format a datetime for display."""
    if dt is None:
        return "—"
    return dt.strftime("%Y-%m-%d %H:%M")


def format_tags(tag_associations: list) -> Text:
    """Format task-tag associations for display."""
    if not tag_associations:
        return Text("—", style="muted")
    tag_names = []
    for tt in tag_associations:
        if hasattr(tt, "tag") and tt.tag:
            color = tt.tag.color or "#6B7280"
            tag_names.append(f"[{color}]●[/] {tt.tag.name}")
    if not tag_names:
        return Text("—", style="muted")
    return Text.from_markup("  ".join(tag_names))


def format_schedule(task) -> str:
    """Format a task's schedule as a compact string."""
    if not task.start_time:
        return "No schedule"
    time_str = f"{format_time(task.start_time)}–{format_time(task.end_time)}"
    freq_val = task.recurrence_frequency.value if hasattr(task.recurrence_frequency, "value") else str(task.recurrence_frequency or "none")
    rec = format_recurrence(freq_val, task.recurrence_interval or 1, task.recurrence_days)
    return f"{time_str}  ({rec})"


# ── Display Functions ──────────────────────────────────────────────────
def print_header(text: str) -> None:
    """Print a styled header panel."""
    console.print()
    console.print(Panel(
        Text(text, justify="center", style="bold white"),
        border_style="magenta",
        box=box.DOUBLE,
        padding=(1, 4),
    ))
    console.print()


def print_success(message: str) -> None:
    console.print(f"  [success]✓[/] {message}")


def print_error(message: str) -> None:
    console.print(f"  [error]✗[/] {message}")


def print_warning(message: str) -> None:
    console.print(f"  [warning]⚠[/] {message}")


def print_info(message: str) -> None:
    console.print(f"  [info]ℹ[/] {message}")


# ── Task Table ─────────────────────────────────────────────────────────
def display_tasks_table(tasks: list, title: str = "Tasks") -> None:
    """Display a rich table of tasks."""
    if not tasks:
        print_warning("No tasks found.")
        return

    table = Table(
        title=title,
        box=box.ROUNDED,
        title_style="title",
        header_style="bold cyan",
        show_lines=True,
        padding=(0, 1),
    )

    table.add_column("ID", style="muted", width=10)
    table.add_column("Title", min_width=18)
    table.add_column("Status", width=16)
    table.add_column("Priority", width=14)
    table.add_column("Schedule", min_width=22)
    table.add_column("Tags", min_width=10)

    for task in tasks:
        status_val = task.status.value if hasattr(task.status, "value") else str(task.status)
        priority_val = task.priority.value if hasattr(task.priority, "value") else str(task.priority)

        table.add_row(
            task.id,
            task.title,
            format_status(status_val),
            format_priority(priority_val),
            format_schedule(task),
            format_tags(task.tags) if hasattr(task, "tags") else Text("—"),
        )

    console.print()
    console.print(table)
    console.print()


def display_task_detail(task) -> None:
    """Display a single task in detail."""
    status_val = task.status.value if hasattr(task.status, "value") else str(task.status)
    priority_val = task.priority.value if hasattr(task.priority, "value") else str(task.priority)
    freq_val = task.recurrence_frequency.value if hasattr(task.recurrence_frequency, "value") else str(task.recurrence_frequency or "none")

    content = Text()
    content.append("ID:            ", style="bold")
    content.append(f"{task.id}\n", style="muted")
    content.append("Title:         ", style="bold")
    content.append(f"{task.title}\n")
    content.append("Description:   ", style="bold")
    content.append(f"{task.description or '—'}\n")
    content.append("Status:        ", style="bold")
    content.append_text(format_status(status_val))
    content.append("\n")
    content.append("Priority:      ", style="bold")
    content.append_text(format_priority(priority_val))
    content.append("\n")

    # Schedule
    content.append("Time:          ", style="bold")
    if task.start_time:
        content.append(f"{format_time(task.start_time)} – {format_time(task.end_time)}\n")
    else:
        content.append("No schedule\n", style="muted")

    content.append("Date range:    ", style="bold")
    content.append(f"{format_date_obj(task.start_date)} → {format_date_obj(task.end_date)}\n")

    # Recurrence
    content.append("Recurrence:    ", style="bold")
    content.append(f"{format_recurrence(freq_val, task.recurrence_interval or 1, task.recurrence_days)}\n")

    # Tags
    content.append("Tags:          ", style="bold")
    if hasattr(task, "tags"):
        content.append_text(format_tags(task.tags))
    else:
        content.append("—")
    content.append("\n")

    content.append("Created:       ", style="bold")
    content.append(f"{format_datetime_display(task.created_at)}\n")

    if task.completed_at:
        content.append("Completed:     ", style="bold")
        content.append(f"{format_datetime_display(task.completed_at)}\n")

    if task.parent_id:
        content.append("Parent ID:     ", style="bold")
        content.append(f"{task.parent_id}\n")

    if hasattr(task, "subtasks") and task.subtasks:
        content.append("Subtasks:      ", style="bold")
        sub_labels = [f"{s.title} ({s.id})" for s in task.subtasks]
        content.append(", ".join(sub_labels))
        content.append("\n")

    if hasattr(task, "events") and task.events:
        content.append(f"Events:        ", style="bold")
        content.append(f"{len(task.events)} generated\n")

    console.print()
    console.print(Panel(
        content,
        title="[title]Task Detail[/]",
        border_style="cyan",
        box=box.ROUNDED,
        padding=(1, 2),
    ))
    console.print()


# ── Event / Agenda Tables ─────────────────────────────────────────────
def display_events_table(events: list, title: str = "Agenda") -> None:
    """Display a table of events (daily/weekly agenda)."""
    if not events:
        print_warning("No events found for this period.")
        return

    table = Table(
        title=title,
        box=box.ROUNDED,
        title_style="title",
        header_style="bold cyan",
        show_lines=True,
        padding=(0, 1),
    )

    table.add_column("Date", width=12)
    table.add_column("Time", width=14)
    table.add_column("Task", min_width=20)
    table.add_column("Status", width=14)
    table.add_column("Event ID", style="muted", width=10)

    for event in events:
        ev_status = event.status.value if hasattr(event.status, "value") else str(event.status)
        task_title = event.task.title if event.task else "?"

        table.add_row(
            format_date_obj(event.event_date),
            f"{format_time(event.start_time)}–{format_time(event.end_time)}",
            task_title,
            format_event_status(ev_status),
            event.id,
        )

    console.print()
    console.print(table)
    console.print()


# ── Tag Table ──────────────────────────────────────────────────────────
def display_tags_table(tags: list, title: str = "Tags") -> None:
    """Display a rich table of tags."""
    if not tags:
        print_warning("No tags found.")
        return

    table = Table(
        title=title,
        box=box.ROUNDED,
        title_style="title",
        header_style="bold cyan",
        show_lines=True,
        padding=(0, 1),
    )

    table.add_column("ID", style="muted", width=10)
    table.add_column("Name", min_width=15)
    table.add_column("Color", width=10)
    table.add_column("Tasks", width=8, justify="center")

    for tag in tags:
        task_count = len(tag.tasks) if hasattr(tag, "tasks") else 0
        color_display = Text(f"● {tag.color}", style=tag.color or "white")
        table.add_row(
            tag.id,
            tag.name,
            color_display,
            str(task_count),
        )

    console.print()
    console.print(table)
    console.print()


# ── Preferences Display ───────────────────────────────────────────────
def display_preferences(prefs) -> None:
    """Display user preferences."""
    content = Text()
    content.append("Theme:              ", style="bold")
    content.append(f"{prefs.theme}\n")
    content.append("Items per page:     ", style="bold")
    content.append(f"{prefs.items_per_page}\n")
    content.append("Work hours:         ", style="bold")
    content.append(f"{prefs.work_hours_start}:00 — {prefs.work_hours_end}:00\n")
    content.append("Show completed:     ", style="bold")
    content.append(f"{'Yes' if prefs.show_completed else 'No'}\n")
    content.append("Group by priority:  ", style="bold")
    content.append(f"{'Yes' if prefs.group_by_priority else 'No'}\n")

    console.print()
    console.print(Panel(
        content,
        title="[title]User Preferences[/]",
        border_style="cyan",
        box=box.ROUNDED,
        padding=(1, 2),
    ))
    console.print()
