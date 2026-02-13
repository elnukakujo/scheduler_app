from datetime import date, datetime, timedelta
from pydantic import ValidationError
from typing import Optional
import logging
logger = logging.getLogger(__name__)

from ..core.database import db_manager
from ..models import Event, EventStatus, Task
from ..schemas import EventSchema

class EventService:
    """Handles event queries and status updates."""

    def __init__(self):
        self.db = db_manager

    # ── Create ─────────────────────────────────────────────────────────
    def create_event(self, data: EventSchema, as_dict: bool = False) -> Optional[Event | dict]:
        """Create a new event."""

        event = Event(
            id=self.db.generate_new_id(Event),
            **data.model_dump(exclude_none=True)
        )

        result = self.db.insert(event)
        
        if result:
            logger.info(f"Successfully created new event with ID: {result.id}")
        else:
            logger.error(f"Failed to create new event with ID: {event.id}")
            return None

        return result.to_dict() if as_dict else result

    # ── Read ───────────────────────────────────────────────────────────
    def get_event_by_id(self, event_id: str, as_dict: bool = False) -> Optional[Event | dict]:
        """Get an event by ID."""
        event = self.db.find_by_attr(
            Event,
            {"id": event_id}
        )
        if not event:
            logger.warning(f"Event with ID {event_id} not found.")
            return None
        return event.to_dict() if as_dict else event
    
    def list_events(
        self,
        task_ids: list[str] | None = None,
        target_date: Optional[date] = None,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        status: Optional[str] = None,
        as_dict: bool = False
    ) -> list[Event | dict]:
        """List events with optional filters."""
        filters = {}
        if target_date:
            filters["event_date"] = target_date

        events = self.db.find_all(
            Event,
            filters=filters if filters else None
        )

        if task_ids:
            events = [e for e in events if e.task_id in task_ids]
        if from_date and to_date:
            events = [e for e in events if from_date <= e.event_date <= to_date]
        if status:
            events = [e for e in events if e.status.value == status]
        
        if not events or len(events) == 0:
            logger.info("No events found with the given filters.")
            return []

        # Sort: 1) incomplete first, 2) then by start_time (None = whole day = last)
        events.sort(key=lambda e: (
            e.status == EventStatus.COMPLETED,
            e.start_time or datetime.max.time(),
        ))

        return [e.to_dict() for e in events] if as_dict else events

    def get_today_agenda(self) -> list[Event]:
        """Get today's agenda."""
        return self.list_events(target_date=date.today())

    def get_week_agenda(self, start_date: Optional[date] = None) -> list[Event]:
        """Get a week's agenda starting from the given date (default: today)."""
        start = start_date or date.today()
        end = start + timedelta(days=6)
        return self.list_events(from_date=start, to_date=end)

    # ── Update ─────────────────────────────────────────────────────────
    def update_event(self, event_id: str, data: EventSchema, as_dict: bool = False) -> Optional[Event]:
        """Update an event's status."""
        existing_event = self.get_event_by_id(event_id)
        if not existing_event:
            logger.warning(f"Event with ID {event_id} not found for update. Skipping ...")
            return None

        event = Event(
            id = event_id,
            **data.model_dump(exclude_none=True)
        )

        result = self.db.modify(event)

        if result:
            logger.info(f"Updated Event item successfully: {event.id}")
        else:
            logger.error(f"Failed to update Event item: {event.id}")
            return None

        return result.to_dict() if as_dict else result

    def complete_event(self, event_id: str, as_dict: bool = False) -> Optional[Event]:
        """Mark an event as completed."""
        existing_event = self.get_event_by_id(event_id)
        if not existing_event:
            logger.warning(f"Event with ID {event_id} not found for completion. Skipping ...")
            return None
        
        existing_event.status = EventStatus.COMPLETED
        existing_event.completed_at = datetime.now()

        result = self.db.modify(existing_event)

        if result:
            logger.info(f"Marked Event item as completed successfully: {existing_event.id}")
        else:
            logger.error(f"Failed to mark Event item as completed: {existing_event.id}")
            return None

        return result.to_dict() if as_dict else result

    def cancel_event(self, event_id: str, as_dict: bool = False) -> Optional[Event]:
        """Cancel an event."""
        existing_event = self.get_event_by_id(event_id)
        if not existing_event:
            logger.warning(f"Event with ID {event_id} not found for cancellation. Skipping ...")
            return None
        
        existing_event.status = EventStatus.CANCELLED
        result = self.db.modify(existing_event)

        if result:
            logger.info(f"Cancelled Event item successfully: {existing_event.id}")
        else:
            logger.error(f"Failed to cancel Event item: {existing_event.id}")
            return None

        return result.to_dict() if as_dict else result

    # ── Delete ─────────────────────────────────────────────────────────
    def delete_event(self, event_id: str) -> bool:
        """Delete an event by ID (cascades to events and tag associations)."""
        event = self.db.find_by_attr(Event, {"id": event_id})
        if not event:
            logger.warning(f"Event with ID {event_id} not found for deletion. Skipping ...")
            return False
        
        result = self.db.delete(event)

        if result:
            logger.info(f"Deleted Event with ID: {event_id}")
        else:
            logger.error(f"Failed to delete Event with ID: {event_id}")
        
        return result
