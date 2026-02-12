from sqlalchemy import Column, Integer, String, DateTime, Time, Date, Enum, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import date, datetime, timedelta
import enum

from .base import BaseModel

class TaskStatus(enum.Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"

class PriorityLevel(enum.Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class RecurrenceFrequency(enum.Enum):
    NONE = "none"        # One-time task
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"

class Task(BaseModel):
    """What needs to be done - user creates this"""
    __tablename__ = "tasks"
    
    # Identity
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    
    # Status
    status = Column(Enum(TaskStatus), default=TaskStatus.TODO)
    priority = Column(Enum(PriorityLevel), default=PriorityLevel.MEDIUM)
    
    # Scheduling - When this task happens
    start_date = Column(Date, default=date.today(), nullable=False)                           # First occurrence
    end_date = Column(Date, default=date.today() + timedelta(days=30), nullable=False)        # Last occurrence / deadline
    start_time = Column(Time, nullable=True)     # Time of day (09:00)
    end_time = Column(Time, nullable=True)       # End time (09:30)
    
    # Recurrence
    recurrence_frequency = Column(Enum(RecurrenceFrequency), default=RecurrenceFrequency.NONE)
    recurrence_interval = Column(Integer, default=1)  # Every N days
    
    # Weekly: store as comma-separated string "0,2,6" for Mon,Wed,Sun
    # SQLite doesn't have array type, so we use string
    recurrence_days = Column(String(20), nullable=True)  # "0,2,6"
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Hierarchy
    parent_id = Column(String, ForeignKey('tasks.id'), nullable=True)
    
    # Relationships
    parent = relationship("Task", remote_side="Task.id", backref="subtasks")
    events = relationship("Event", back_populates="task", cascade="all, delete-orphan")
    tags = relationship("TaskTag", back_populates="task", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"{super().__repr__()} {self.title}>"
    
    @property
    def recurrence_days_list(self):
        """Get list of weekday numbers [0,2,6]"""
        if not self.recurrence_days:
            return []
        return [int(d) for d in self.recurrence_days.split(',')]
    
    @recurrence_days_list.setter
    def recurrence_days_list(self, days):
        """Set from list [0,2,6]"""
        if days:
            self.recurrence_days = ','.join(str(d) for d in sorted(days))
        else:
            self.recurrence_days = None

    def to_dict(self) -> dict:
        """Convert Task instance to dictionary for JSON serialization."""
        return {
            **super().to_dict(),
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "start_time": self.start_time.strftime("%H:%M") if self.start_time else None,
            "end_time": self.end_time.strftime("%H:%M") if self.end_time else None,
            "recurrence_frequency": self.recurrence_frequency.value,
            "recurrence_interval": self.recurrence_interval,
            "recurrence_days": self.recurrence_days_list,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "parent_id": self.parent_id,
        }