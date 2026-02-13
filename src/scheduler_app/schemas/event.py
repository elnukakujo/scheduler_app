from datetime import date, time, datetime
from typing import Optional
from pydantic import model_validator

from .base import BaseSchema
from ..models import EventStatus

class EventSchema(BaseSchema):
    
    # When
    event_date: date
    start_time: Optional[time] = None           # None = whole day
    end_time: Optional[time] = None             # None = whole day
    
    # Status
    status: str = "scheduled"                   # Default status
    completed_at: Optional[datetime] = None     # Set when status is updated to completed
    
    # Foreign keys
    task_id: Optional[str] = None               # Will be set when creating an event from a task

    @model_validator(mode="before")
    def validate_fields(cls, values):
        # Validate status
        status = values.get("status", "scheduled")
        try:
            EventStatus(status)
        except ValueError as exc:
            raise ValueError(f"Invalid event status: {status}") from exc
        
        # Validate time logic
        start_time = values.get("start_time")
        end_time = values.get("end_time")
        if start_time and end_time and start_time >= end_time:
            raise ValueError("start_time must be before end_time")
        
        return values
    
"""
@dataclass
class EventUpdateSchema:
Schema for updating an event's status.
    status: Optional[str] = None  # scheduled, completed, cancelled

    def validate(self) -> list[str]:
        errors = []
        if self.status is not None and self.status not in ("scheduled", "completed", "cancelled"):
            errors.append(f"Invalid event status: {self.status}")
        return errors"""
