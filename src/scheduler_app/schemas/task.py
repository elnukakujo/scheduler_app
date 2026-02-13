from datetime import date, time, datetime, timedelta
from typing import List, Optional
from pydantic import model_validator
from logging import getLogger
logger = getLogger(__name__)

from .base import BaseSchema
from .tag import TagSchema
from ..models import TaskStatus, PriorityLevel, RecurrenceFrequency 

class TaskSchema(BaseSchema):
    """Schema for creating a new task."""
    title: str
    description: Optional[str] = None
    
    # Status
    status: Optional[TaskStatus] = TaskStatus.TODO
    priority: Optional[PriorityLevel] = PriorityLevel.MEDIUM
    
    # Scheduling - When this task happens
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    
    # Recurrence
    recurrence_frequency: Optional[RecurrenceFrequency] = RecurrenceFrequency.NONE                # none, daily, weekly, monthly, yearly
    recurrence_interval: Optional[int] = None                   # If recurrence_frequency is set, specify the interval (every N days/weeks/months/years) as integers separated by commas. For example, "1,3,5" for next day then 3 days later then 5 days later if 'daily' was specified.
    
    # Metadata
    created_at: datetime = datetime.now()
    completed_at: Optional[datetime] = None
    
    # Foreign keys
    parent_id: Optional[str] = None
    tags: Optional[List[TagSchema]] = None                      # List of tags to associate with this task

    @model_validator(mode="before")
    def validate_fields(cls, values):
        errors = []
        title = values.get("title", "").strip()
        if not title:
            errors.append("Title cannot be empty.")
        elif len(title) > 200:
            errors.append("Title must be at most 200 characters.")

        start_time = values.get("start_time")
        end_time = values.get("end_time")
        if start_time and end_time and start_time >= end_time:
            logger.warning("start_time is after or equal to end_time. Adjusting end_time to be 1 hour after start_time.")
            values["end_time"] = (datetime.combine(date.today(), start_time) + timedelta(hours=1)).time()
        
        start_date = values.get("start_date")
        end_date = values.get("end_date")
        if start_date and end_date and start_date > end_date:
            logger.warning("start_date is after end_date. Adjusting end_date to match start_date.")
            values["end_date"] = start_date

        if values.get("completed_at") is None and values.get("status") == TaskStatus.COMPLETED:
            logger.warning("Task marked as completed but completed_at is None. Setting completed_at to current time.")
            values["completed_at"] = datetime.now()
        
        if errors:
            raise ValueError("; ".join(errors))
        return values