"""Service layer for Event operations (agenda views, status updates)."""

import logging
from datetime import date, datetime, timedelta
from typing import Optional

from ..core.database import db_manager
from ..models.event import Event, EventStatus
from pydantic import ValidationError

from ..schemas.event import EventSchema

logger = logging.getLogger(__name__)


class EventService:
    """Handles event queries and status updates."""

    def __init__(self):
        self.db = db_manager

    def get_event(self, event_id: str) -> Optional[Event]:
        """Get a single event by ID."""
        return self.db.get_by_id(Event, event_id)

    def get_events_for_date(self, target_date: date) -> list[Event]:
        """Get all events for a specific date, sorted by start_time."""
        events = self.db.find_all(Event, filters={"event_date": target_date})
        events.sort(key=lambda e: e.start_time or datetime.min.time())
        return events

    def get_events_for_range(self, from_date: date, to_date: date) -> list[Event]:
        """Get all events in a date range, sorted by date then time."""
        all_events = self.db.find_all(Event)
        filtered = [e for e in all_events if from_date <= e.event_date <= to_date]
        filtered.sort(key=lambda e: (e.event_date, e.start_time or datetime.min.time()))
        return filtered

    def get_today_agenda(self) -> list[Event]:
        """Get today's agenda."""
        return self.get_events_for_date(date.today())

    def get_week_agenda(self, start_date: Optional[date] = None) -> list[Event]:
        """Get a week's agenda starting from the given date (default: today)."""
        start = start_date or date.today()
        end = start + timedelta(days=6)
        return self.get_events_for_range(start, end)

    def update_event_status(self, event_id: str, status: str) -> Optional[Event]:
        """Update an event's status."""
        event = self.get_event(event_id)
        if not event:
            return None

        payload = {
            "event_date": event.event_date,
            "start_time": event.start_time,
            "end_time": event.end_time,
            "status": status,
            "completed_at": event.completed_at,
            "task_id": event.task_id,
        }

        try:
            EventSchema.model_validate(payload)
        except ValidationError as exc:
            logger.warning(f"Validation errors: {exc}")
            return None

        event.status = EventStatus(status)
        if status == "completed":
            event.completed_at = datetime.now()
        elif event.completed_at:
            event.completed_at = None

        return self.db.modify(event)

    def complete_event(self, event_id: str) -> Optional[Event]:
        """Mark an event as completed."""
        return self.update_event_status(event_id, "completed")

    def cancel_event(self, event_id: str) -> Optional[Event]:
        """Cancel an event."""
        return self.update_event_status(event_id, "cancelled")

    def delete_event(self, event_id: str) -> bool:
        """Delete a single event."""
        event = self.get_event(event_id)
        if not event:
            return False
        return self.db.delete(event)
