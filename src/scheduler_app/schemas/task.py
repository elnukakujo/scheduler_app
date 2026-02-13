from datetime import date, time, datetime, timedelta
from typing import Optional
from pydantic import model_validator

from .base import BaseSchema
from ..models import TaskStatus, PriorityLevel, RecurrenceFrequency 

class TaskSchema(BaseSchema):
    """Schema for creating a new task."""
    title: str
    description: Optional[str] = None
    
    # Status
    status: str = "todo"
    priority: str = "medium"
    
    # Scheduling - When this task happens
    start_date: date = date.today()                             # First occurrence of event
    end_date: date = date.today() + timedelta(days=30)          # Last occurrence of event
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    
    # Recurrence
    recurrence_frequency: Optional[str] = "none"                # none, daily, weekly, monthly, yearly
    recurrence_interval: Optional[int] = None                   # If recurrence_frequency is set, specify the interval (every N days/weeks/months/years) as integers separated by commas. For example, "1,3,5" for next day then 3 days later then 5 days later if 'daily' was specified.
    
    # Metadata
    created_at: datetime = datetime.now()
    completed_at: Optional[datetime] = None
    
    # Foreign keys
    parent_id: Optional[str] = None

    @model_validator(mode="before")
    def validate_fields(cls, values):
        errors = []
        title = values.get("title", "").strip()
        if not title:
            errors.append("Title cannot be empty.")
        elif len(title) > 200:
            errors.append("Title must be at most 200 characters.")
            
        status = values.get("status", "todo")
        try:
            TaskStatus(status)
        except ValueError as exc:
            errors.append(f"Invalid status: {status}")

        priority = values.get("priority", "medium")
        try:
            PriorityLevel(priority)
        except ValueError as exc:
            errors.append(f"Invalid priority: {priority}")
        
        recurrence = values.get("recurrence_frequency", "none")
        try:
            RecurrenceFrequency(recurrence)
        except ValueError as exc:
            errors.append(f"Invalid recurrence frequency: {recurrence}")

        start_time = values.get("start_time")
        end_time = values.get("end_time")
        if start_time and end_time and start_time >= end_time:
            errors.append("start_time must be before end_time")
        
        start_date = values.get("start_date")
        end_date = values.get("end_date")
        if start_date and end_date and start_date > end_date:
            errors.append("start_date must be on or before end_date")
        
        return errors
"""

@dataclass
class TaskUpdateSchema:
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None  # todo, in_progress, completed
    priority: Optional[str] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    recurrence_frequency: Optional[str] = None
    recurrence_interval: Optional[int] = None
    recurrence_days: Optional[list[int]] = None
    parent_id: Optional[str] = None

    def validate(self) -> list[str]:
        errors = []
        if self.title is not None:
            if not self.title.strip():
                errors.append("Title cannot be empty.")
            elif len(self.title) > 200:
                errors.append("Title must be at most 200 characters.")
        if self.status is not None and self.status not in ("todo", "in_progress", "completed"):
            errors.append(f"Invalid status: {self.status}")
        if self.priority is not None and self.priority not in ("high", "medium", "low"):
            errors.append(f"Invalid priority: {self.priority}")
        if self.recurrence_frequency is not None and self.recurrence_frequency not in (
            "none", "daily", "weekly", "monthly", "yearly"
        ):
            errors.append(f"Invalid recurrence: {self.recurrence_frequency}")
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            errors.append("Start time must be before end time.")
        if self.start_date and self.end_date and self.start_date > self.end_date:
            errors.append("Start date must be on or before end date.")
        if self.recurrence_days:
            for d in self.recurrence_days:
                if d not in range(7):
                    errors.append(f"Invalid weekday number: {d}")
                    break
        if self.recurrence_interval is not None and self.recurrence_interval < 1:
            errors.append("Recurrence interval must be at least 1.")
        return errors"""