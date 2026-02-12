"""Schemas for validating and structuring event data."""

from dataclasses import dataclass
from datetime import date, time
from typing import Optional


@dataclass
class EventUpdateSchema:
    """Schema for updating an event's status."""
    status: Optional[str] = None  # scheduled, completed, cancelled

    def validate(self) -> list[str]:
        errors = []
        if self.status is not None and self.status not in ("scheduled", "completed", "cancelled"):
            errors.append(f"Invalid event status: {self.status}")
        return errors
