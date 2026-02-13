"""CLI commands for agenda and event management."""

from datetime import date, timedelta

import questionary
from questionary import Style

from ..services.event import EventService
from ..utils.display import (
    display_events_table,
    print_success,
    print_error,
    print_warning,
    print_header,
    console,
)
from ..utils.helpers import parse_date, format_date_obj

prompt_style = Style([
    ("qmark", "fg:magenta bold"),
    ("question", "fg:white bold"),
    ("answer", "fg:cyan bold"),
    ("pointer", "fg:magenta bold"),
    ("highlighted", "fg:magenta bold"),
    ("selected", "fg:cyan"),
    ("separator", "fg:magenta"),
    ("instruction", "fg:white"),
])


def agenda_menu() -> None:
    """Main agenda / event management menu."""
    event_service = EventService()

    while True:
        try:
            print_header("Agenda")
            action = questionary.select(
                "What would you like to do?",
                choices=[
                    "📅  Today's agenda",
                    "📆  This week's agenda",
                    "🔍  View agenda for date",
                    "✅  Complete event",
                    "❌  Cancel event",
                    "🗑️   Delete event",
                    "⬅️   Back to main menu",
                ],
                style=prompt_style,
            ).ask()

            if action is None or "Back" in action:
                break
            elif "Today" in action:
                _today_agenda(event_service)
            elif "week" in action:
                _week_agenda(event_service)
            elif "View agenda" in action:
                _date_agenda(event_service)
            elif "Complete" in action:
                _complete_event(event_service)
            elif "Cancel" in action:
                _cancel_event(event_service)
            elif "Delete" in action:
                _delete_event(event_service)
        except KeyboardInterrupt:
            break


def _today_agenda(service: EventService) -> None:
    """Show today's agenda."""
    today = date.today()
    events = service.get_today_agenda()
    display_events_table(events, title=f"Today — {today.strftime('%A, %B %d %Y')}")


def _week_agenda(service: EventService) -> None:
    """Show this week's agenda (today + 6 days)."""
    today = date.today()
    end = today + timedelta(days=6)
    events = service.get_week_agenda()
    display_events_table(
        events,
        title=f"Week — {today.strftime('%b %d')} to {end.strftime('%b %d %Y')}",
    )


def _date_agenda(service: EventService) -> None:
    """View agenda for a specific date or date range."""
    date_str = questionary.text(
        "Enter date (YYYY-MM-DD):",
        style=prompt_style,
    ).ask()
    if not date_str:
        return

    target = parse_date(date_str)
    if not target:
        print_error("Invalid date format.")
        return

    range_end = questionary.text(
        "End date for range (YYYY-MM-DD, leave blank for single day):",
        style=prompt_style,
    ).ask()

    if range_end:
        end = parse_date(range_end)
        if not end:
            print_error("Invalid end date.")
            return
        events = service.list_events(from_date=target, to_date=end)
        display_events_table(
            events,
            title=f"Agenda — {target.strftime('%b %d')} to {end.strftime('%b %d %Y')}",
        )
    else:
        events = service.list_events(target_date=target)
        display_events_table(events, title=f"Agenda — {target.strftime('%A, %B %d %Y')}")


def _complete_event(service: EventService) -> None:
    """Mark an event as completed."""
    event = _select_event(service, "Select an event to complete:", status_filter="scheduled")
    if not event:
        return

    result = service.complete_event(event.id)
    if result:
        task_title = event.task.title if event.task else event.task_id
        print_success(
            f"Completed: {task_title} on {format_date_obj(event.event_date)}"
        )
    else:
        print_error("Failed to complete event.")


def _cancel_event(service: EventService) -> None:
    """Cancel a scheduled event."""
    event = _select_event(service, "Select an event to cancel:", status_filter="scheduled")
    if not event:
        return

    result = service.cancel_event(event.id)
    if result:
        task_title = event.task.title if event.task else event.task_id
        print_success(
            f"Cancelled: {task_title} on {format_date_obj(event.event_date)}"
        )
    else:
        print_error("Failed to cancel event.")


def _delete_event(service: EventService) -> None:
    """Delete a single event."""
    event = _select_event(service, "Select an event to delete:")
    if not event:
        return

    task_title = event.task.title if event.task else event.task_id
    confirm = questionary.confirm(
        f"Delete event for '{task_title}' on {format_date_obj(event.event_date)}?",
        default=False,
        style=prompt_style,
    ).ask()

    if confirm:
        if service.delete_event(event.id):
            print_success("Event deleted.")
        else:
            print_error("Failed to delete event.")


def _select_event(service: EventService, prompt: str = "Select an event:", status_filter: str | None = None):
    """Helper to pick an event. Optionally filter by status."""
    # Show upcoming events (today + 30 days)
    today = date.today()
    events = service.list_events(from_date=today, to_date=today + timedelta(days=30))

    if status_filter:
        events = [e for e in events if (e.status.value if hasattr(e.status, "value") else str(e.status)) == status_filter]

    if not events:
        print_warning("No matching events found.")
        return None

    choices = []
    for e in events:
        task_title = e.task.title if e.task else e.task_id
        date_str = e.event_date.strftime("%Y-%m-%d")
        time_str = e.start_time.strftime("%H:%M") if e.start_time else "—"
        choices.append(f"{task_title}  {date_str} {time_str} ({e.id})")

    selected = questionary.select(
        prompt,
        choices=choices,
        style=prompt_style,
    ).ask()
    if selected is None:
        return None

    event_id = selected.split("(")[-1].rstrip(")")
    return service.get_event_by_id(event_id)
