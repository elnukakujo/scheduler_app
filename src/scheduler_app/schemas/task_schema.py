"""Schemas for validating and structuring task data."""

from dataclasses import dataclass, field
from datetime import date, time
from typing import Optional


WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@dataclass
class TaskCreateSchema:
    """Schema for creating a new task."""
    title: str
    description: Optional[str] = None
    priority: str = "medium"  # high, medium, low
    # Scheduling
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    # Recurrence
    recurrence_frequency: str = "none"  # none, daily, weekly, monthly, yearly
    recurrence_interval: int = 1
    recurrence_days: Optional[list[int]] = None  # [0,2,6] for Mon,Wed,Sun
    # Hierarchy
    parent_id: Optional[str] = None
    tag_ids: list[str] = field(default_factory=list)

    def validate(self) -> list[str]:
        errors = []
        if not self.title or not self.title.strip():
            errors.append("Title is required.")
        elif len(self.title) > 200:
            errors.append("Title must be at most 200 characters.")
        if self.priority not in ("high", "medium", "low"):
            errors.append(f"Invalid priority: {self.priority}")
        if self.recurrence_frequency not in ("none", "daily", "weekly", "monthly", "yearly"):
            errors.append(f"Invalid recurrence: {self.recurrence_frequency}")
        # If one time is set, both must be set
        if self.start_time and not self.end_time:
            errors.append("End time is required when start time is set.")
        if self.end_time and not self.start_time:
            errors.append("Start time is required when end time is set.")
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            errors.append("Start time must be before end time.")
        if self.start_date and self.end_date and self.start_date > self.end_date:
            errors.append("Start date must be on or before end date.")
        if self.recurrence_frequency == "weekly" and not self.recurrence_days:
            errors.append("Recurrence days required for weekly recurrence.")
        if self.recurrence_days:
            for d in self.recurrence_days:
                if d not in range(7):
                    errors.append(f"Invalid weekday number: {d}")
                    break
        if self.recurrence_interval < 1:
            errors.append("Recurrence interval must be at least 1.")
        return errors


@dataclass
class TaskUpdateSchema:
    """Schema for updating an existing task."""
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
        return errors