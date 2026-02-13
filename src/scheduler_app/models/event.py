from sqlalchemy import Column, String, DateTime, Time, Date, Enum, ForeignKey
from sqlalchemy.orm import relationship
import enum

from .base import BaseModel

class EventStatus(enum.Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class Event(BaseModel):
    """Generated calendar entry - ONE task can create ONE event per day"""
    __tablename__ = "events"
    
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    
    # When
    event_date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=True)   # None = whole day
    end_time = Column(Time, nullable=True)     # None = whole day
    
    # Status
    status = Column(Enum(EventStatus), default=EventStatus.SCHEDULED)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationship
    task = relationship("Task", back_populates="events")
    
    def __repr__(self):
        return f"{super().__repr__()} {self.start_time}>"
    
    def to_dict(self) -> dict:
        return {
            **super().to_dict(),
            "task_id": self.task_id,
            "event_date": self.event_date.isoformat(),
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status.value,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }
    