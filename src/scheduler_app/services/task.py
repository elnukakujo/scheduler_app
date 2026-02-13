from datetime import datetime, date, timedelta
from typing import Optional
import calendar
import logging
logger = logging.getLogger(__name__)

from ..core import db_manager
from ..models import (
    Task,
    TaskStatus,
    PriorityLevel,
    RecurrenceFrequency,
    Event,
    EventStatus,
    TaskTag,
)
from ..schemas import TaskSchema, EventSchema
from .tag import TagService
tag_service = TagService()
from .event import EventService
event_service = EventService()

class TaskService:
    """Handles all task-related operations."""

    def __init__(self):
        self.db = db_manager

    # ── Event generation ───────────────────────────────────────────────
    def _generate_event_dates(self, task: Task) -> list[date]:
        """Compute all calendar dates for a task based on its recurrence."""
        if not task.start_date:
            return []
        start = task.start_date
        end = task.end_date or start
        freq = task.recurrence_frequency or RecurrenceFrequency.NONE
        interval = task.recurrence_interval or 1
        
        dates: list[date] = []
        
        if freq == RecurrenceFrequency.NONE:
            return [start]
        
        current = start
        while current <= end:
            if freq == RecurrenceFrequency.DAILY:
                dates.append(current)
                current += timedelta(days=interval)
                
            elif freq == RecurrenceFrequency.WEEKLY:
                target_days = task.recurrence_days_list
                if not target_days:
                    # Default to the start_date's weekday
                    target_days = [start.weekday()]
                
                # Walk day-by-day within each week span
                week_start = current
                week_end = current + timedelta(days=7 * interval - 1)
                for d in range(7):
                    day = week_start + timedelta(days=d)
                    if day > end:
                        break
                    if day.weekday() in target_days:
                        dates.append(day)
                current = week_start + timedelta(weeks=interval)
                
            elif freq == RecurrenceFrequency.MONTHLY:
                dates.append(current)
                # Advance by N months
                month = current.month - 1 + interval
                year = current.year + month // 12
                month = month % 12 + 1
                day = min(start.day, calendar.monthrange(year, month)[1])
                current = date(year, month, day)
                
            elif freq == RecurrenceFrequency.YEARLY:
                dates.append(current)
                year = current.year + interval
                day = min(start.day, calendar.monthrange(year, start.month)[1])
                current = date(year, start.month, day)
            else:
                dates.append(current)
                break
        
        return dates

    def _generate_events_for_task(self, task: Task) -> list[Event]:
        """Create and persist Event objects for every date of a task via EventService."""
        event_dates = self._generate_event_dates(task)
        events: list[Event] = []
        
        for d in event_dates:
            schema = EventSchema(
                task_id=task.id,
                event_date=d,
                start_time=task.start_time,
                end_time=task.end_time,
                status=EventStatus.SCHEDULED,
            )
            event = event_service.create_event(schema)
            if event:
                events.append(event)
        
        logger.info(f"Generated {len(events)} events for task {task.id}")
        return events

    def _delete_scheduled_events(self, task_id: str) -> int:
        """Delete all SCHEDULED events for a task. Returns count deleted."""
        # Use EventService to list events filtered by task_id
        existing_events = event_service.list_events(task_ids=[task_id])
        
        count = 0
        for event in existing_events:
            if event.status == EventStatus.SCHEDULED:
                # Use EventService to delete the event
                if event_service.delete_event(event.id):
                    count += 1
        
        if count > 0:
            logger.info(f"Deleted {count} scheduled events for task {task_id}")
        
        return count

    def _regenerate_events(self, task: Task) -> None:
        """Delete scheduled events and recreate them from the task's schedule."""
        # Delete old scheduled events
        deleted_count = self._delete_scheduled_events(task.id)
        
        # Generate new events
        new_events = self._generate_events_for_task(task)
        
        logger.info(
            f"Regenerated events for task {task.id}: "
            f"deleted {deleted_count}, created {len(new_events)}"
        )

    # ── Helper: Resolve tags ───────────────────────────────────────────
    def _resolve_tags(self, task_id: str, tag_schemas: list) -> list[TaskTag]:
        """
        Resolve tag schemas to TaskTag associations.
        Creates new tags if they don't exist, or finds existing ones by name.
        """
        if not tag_schemas:
            return []
        
        task_tags = []
        for tag_schema in tag_schemas:
            # Try to find existing tag by name (case-insensitive)
            existing_tag = tag_service.get_tag_by_name(tag_schema.name)
            
            if existing_tag:
                # Use existing tag
                tag_obj = existing_tag
                logger.debug(f"Using existing tag: {tag_obj.name} (ID: {tag_obj.id})")
            else:
                # Create new tag
                tag_obj = tag_service.create_tag(tag_schema)
                if not tag_obj:
                    logger.warning(f"Failed to create tag: {tag_schema.name}")
                    continue
                logger.debug(f"Created new tag: {tag_obj.name} (ID: {tag_obj.id})")
            
            # Create TaskTag association
            task_tag = TaskTag(
                id=self.db.generate_new_id(TaskTag),
                task_id=task_id,
                tag_id=tag_obj.id
            )
            task_tags.append(task_tag)
        
        return task_tags

    # ── Create ─────────────────────────────────────────────────────────
    def create_task(self, data: TaskSchema, as_dict: bool = False) -> Optional[Task | dict]:
        """Create a new task from a validated payload."""
        resolved_tags = []
        for tag_schema in (data.tags or []):
            tag_obj = tag_service.create_tag(tag_schema)
            if tag_obj:
                resolved_tags.append(tag_obj)

        task = Task(
            id=self.db.generate_new_id(Task),
            **data.model_dump(exclude_none=True, exclude={"tags"})
        )
        task.tags = self._resolve_tags(task.id, data.tags or [])

        result = self.db.insert(task)

        if result:
            logger.info(f"Created new task with ID: {result.id}")
            self._regenerate_events(result)
        else:
            logger.error(f"Failed to create new task with ID: {task.id}")
            return None

        return result.to_dict() if as_dict else result

    # ── Read ───────────────────────────────────────────────────────────
    def get_task(self, task_id: str, as_dict: bool = False) -> Optional[Task | dict]:
        """Get a single task by ID."""
        task = self.db.find_by_attr(
            Task,
            {"id": task_id}
        )
        if not task:
            logger.warning(f"Task with ID {task_id} not found.")
            return None
        return task.to_dict() if as_dict else task

    def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        tag_ids: Optional[list[str]] = None,
        show_completed: bool = True,
        parent_only: bool = False,
        as_dict: bool = False
    ) -> list[Task | dict]:
        """List tasks with optional filters."""
        filters = {}
        if status:
            filters["status"] = TaskStatus(status)
        if priority:
            filters["priority"] = PriorityLevel(priority)

        tasks = self.db.find_all(
            Task,
            filters=filters if filters else None
        )

        if tag_ids:
            tasks = [t for t in tasks if any(tt.tag_id in tag_ids for tt in t.tags)]

        if not show_completed:
            tasks = [t for t in tasks if t.status != TaskStatus.COMPLETED]

        if parent_only:
            tasks = [t for t in tasks if t.parent_id is None]
        
        if not tasks or len(tasks) == 0:
            logger.info("No tasks found with the given filters.")
            return []

        # Sort: incomplete first, then by priority weight, then start_time
        priority_order = {PriorityLevel.HIGH: 0, PriorityLevel.MEDIUM: 1, PriorityLevel.LOW: 2}
        tasks.sort(key=lambda t: (
            t.status == TaskStatus.COMPLETED,
            priority_order.get(t.priority, 99),
            t.start_time or datetime.max.time(),
        ))

        return [t.to_dict() for t in tasks] if as_dict else tasks

    # ── Update ─────────────────────────────────────────────────────────
    def update_task(self, task_id: str, data: TaskSchema, as_dict: bool = False) -> Optional[Task]:
        """Update an existing task."""
        existing_task = self.get_task(task_id)
        if not existing_task:
            logger.warning(f"Task with ID {task_id} not found for update. Skipping ...")
            return None

        task = Task(
            id = task_id,
            **data.model_dump(exclude_none=True, exclude={"tags"})
        )

        task.tags = self._resolve_tags(task_id, data.tags or [])

        result = self.db.modify(task)

        if result:
            logger.info(f"Updated Task item successfully: {task.id}")
            self._regenerate_events(result)
        else:
            logger.error(f"Failed to update Task item: {task.id}")
            return None

        return result.to_dict() if as_dict else result

    def complete_task(self, task_id: str, as_dict: bool = False) -> Optional[Task]:
        """Mark a task as completed and cancel remaining scheduled events."""
        existing_task = self.db.find_by_attr(Task, {"id": task_id})
        if not existing_task:
            logger.warning(f"Task with ID {task_id} not found for completion. Skipping ...")
            return None
        
        existing_task.status = TaskStatus.COMPLETED
        existing_task.completed_at = datetime.now()
        result = self.db.modify(existing_task)

        if result:
            logger.info(f"Successfully marked Task as completed: {task_id}")
            # Cancel all remaining scheduled events
            remaining_events = event_service.list_events(task_ids=[task_id])
            for event in remaining_events:
                if event.status == EventStatus.SCHEDULED:
                    event_service.cancel_event(event.id)
            logger.info(f"Cancelled remaining scheduled events for task {task_id}")
        else:
            logger.error(f"Failed to mark Task as completed: {task_id}")
            return None
        
        return result.to_dict() if as_dict else result

    # ── Delete ─────────────────────────────────────────────────────────
    def delete_task(self, task_id: str) -> bool:
        """Delete a task by ID (cascades to events and tag associations)."""
        task = self.db.find_by_attr(Task, {"id": task_id})
        if not task:
            logger.warning(f"Task with ID {task_id} not found for deletion. Skipping ...")
            return False
        
        result = self.db.delete(task)

        if result:
            logger.info(f"Deleted Task with ID: {task_id}")
        else:
            logger.error(f"Failed to delete Task with ID: {task_id}")
        
        return result