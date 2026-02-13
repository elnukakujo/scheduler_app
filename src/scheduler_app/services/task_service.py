"""Service layer for Task CRUD and business logic."""

import logging
from datetime import datetime, date, timedelta
from typing import Optional

from ..core.database import db_manager
from ..models.task import Task, TaskStatus, PriorityLevel, RecurrenceFrequency
from ..models.event import Event, EventStatus
from ..models.associations.tasks_tags import TaskTag
from ..utils.helpers import (
    apply_task_defaults,
    normalize_recurrence_days,
    task_to_payload,
    validate_task_payload,
)

logger = logging.getLogger(__name__)


class TaskService:
    """Handles all task-related operations."""

    def __init__(self):
        self.db = db_manager

    # ── Create ─────────────────────────────────────────────────────────
    def create_task(self, payload: dict) -> Optional[Task]:
        """Create a new task from a validated payload."""
        data = apply_task_defaults(payload)
        errors = validate_task_payload(data)
        if errors:
            logger.warning(f"Validation errors: {errors}")
            return None

        new_id = self.db.generate_new_id(Task)

        rec_days_str = normalize_recurrence_days(data.get("recurrence_days"))

        status_value = data.get("status", "todo")
        priority_value = data.get("priority", "medium")
        frequency_value = data.get("recurrence_frequency", "none")

        completed_at = data.get("completed_at")
        if status_value == "completed" and completed_at is None:
            completed_at = datetime.now()

        task = Task(
            id=new_id,
            title=data["title"].strip(),
            description=data.get("description").strip() if data.get("description") else None,
            status=TaskStatus(status_value),
            priority=PriorityLevel(priority_value),
            start_time=data.get("start_time"),
            end_time=data.get("end_time"),
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
            recurrence_frequency=RecurrenceFrequency(frequency_value),
            recurrence_interval=data.get("recurrence_interval") or 1,
            recurrence_days=rec_days_str,
            parent_id=data.get("parent_id"),
            created_at=data.get("created_at") or datetime.now(),
            completed_at=completed_at,
        )

        task = self.db.insert(task)
        if task is None:
            return None

        # Attach tags if provided
        if data.get("tag_ids"):
            self._set_task_tags(task.id, data["tag_ids"])

        # Auto-generate events only for leaf tasks (no subtasks)
        # Parent/abstract tasks don't get events
        if not data.get("parent_id"):
            # This is a top-level task — if it later gets subtasks, events will be cleared
            self.generate_events(task.id, task.start_date, task.end_date)
        else:
            # This is a subtask — generate events for it
            self.generate_events(task.id, task.start_date, task.end_date)
            # Clear events from the parent since it's now abstract
            self._clear_all_events(data.get("parent_id"))

        task = self.get_task(task.id)
        return task

    # ── Read ───────────────────────────────────────────────────────────
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a single task by ID."""
        return self.db.get_by_id(Task, task_id)

    def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        show_completed: bool = True,
        parent_only: bool = False,
    ) -> list[Task]:
        """List tasks with optional filters."""
        filters = {}
        if status:
            filters["status"] = TaskStatus(status)
        if priority:
            filters["priority"] = PriorityLevel(priority)

        tasks = self.db.find_all(Task, filters=filters if filters else None)

        if not show_completed:
            tasks = [t for t in tasks if t.status != TaskStatus.COMPLETED]

        if parent_only:
            tasks = [t for t in tasks if t.parent_id is None]

        # Sort: incomplete first, then by priority weight, then start_time
        priority_order = {PriorityLevel.HIGH: 0, PriorityLevel.MEDIUM: 1, PriorityLevel.LOW: 2}
        tasks.sort(key=lambda t: (
            t.status == TaskStatus.COMPLETED,
            priority_order.get(t.priority, 99),
            t.start_time or datetime.max.time(),
        ))

        return tasks

    # ── Update ─────────────────────────────────────────────────────────
    def update_task(self, task_id: str, updates: dict) -> Optional[Task]:
        """Update an existing task."""
        task = self.get_task(task_id)
        if not task:
            return None

        merged = task_to_payload(task)
        merged.update({k: v for k, v in updates.items() if v is not None})

        errors = validate_task_payload(merged)
        if errors:
            logger.warning(f"Validation errors: {errors}")
            return None

        status_value = merged.get("status")

        if "title" in updates:
            task.title = updates["title"].strip()
        if "description" in updates:
            task.description = updates["description"].strip() if updates["description"] else None
        if "status" in updates:
            task.status = TaskStatus(status_value)
            if status_value == "completed":
                task.completed_at = datetime.now()
            elif task.completed_at:
                task.completed_at = None
        if "priority" in updates:
            task.priority = PriorityLevel(merged.get("priority"))
        if "start_time" in updates:
            task.start_time = updates["start_time"]
        if "end_time" in updates:
            task.end_time = updates["end_time"]
        if "start_date" in updates:
            task.start_date = updates["start_date"]
        if "end_date" in updates:
            task.end_date = updates["end_date"]
        if "recurrence_frequency" in updates:
            task.recurrence_frequency = RecurrenceFrequency(merged.get("recurrence_frequency"))
        if "recurrence_interval" in updates:
            task.recurrence_interval = updates["recurrence_interval"]
        if "recurrence_days" in updates:
            task.recurrence_days = normalize_recurrence_days(updates.get("recurrence_days"))
        if "parent_id" in updates:
            task.parent_id = updates["parent_id"] if updates["parent_id"] else None

        # Check if schedule-related fields changed
        schedule_changed = any([
            "start_time" in updates,
            "end_time" in updates,
            "start_date" in updates,
            "end_date" in updates,
            "recurrence_frequency" in updates,
            "recurrence_interval" in updates,
            "recurrence_days" in updates,
        ])

        result = self.db.modify(task)

        if result and schedule_changed:
            # Only regenerate events for leaf tasks (no subtasks)
            refreshed = self.get_task(task_id)
            if refreshed and not refreshed.subtasks:
                self._clear_future_events(task_id)
                self.generate_events(task_id, result.start_date, result.end_date)
                result = self.get_task(task_id)

        return result

    def complete_task(self, task_id: str) -> Optional[Task]:
        """Mark a task as completed."""
        return self.update_task(task_id, {"status": "completed"})

    # ── Delete ─────────────────────────────────────────────────────────
    def delete_task(self, task_id: str) -> bool:
        """Delete a task by ID (cascades to events and tag associations)."""
        task = self.get_task(task_id)
        if not task:
            return False
        return self.db.delete(task)

    # ── Event Helpers ──────────────────────────────────────────────────
    def _clear_future_events(self, task_id: str) -> None:
        """Delete future scheduled (not completed/cancelled) events for a task."""
        today = date.today()
        existing = self.db.find_all(Event, filters={"task_id": task_id})
        for e in existing:
            status_val = e.status.value if hasattr(e.status, "value") else str(e.status)
            if e.event_date >= today and status_val == "scheduled":
                self.db.delete(e)

    def _clear_all_events(self, task_id: str) -> None:
        """Delete ALL scheduled events for a task (used when task becomes a parent)."""
        existing = self.db.find_all(Event, filters={"task_id": task_id})
        for e in existing:
            status_val = e.status.value if hasattr(e.status, "value") else str(e.status)
            if status_val == "scheduled":
                self.db.delete(e)

    # ── Event Generation ───────────────────────────────────────────────
    def generate_events(self, task_id: str, from_date: date, to_date: date) -> list[Event]:
        """
        Generate Event entries for a task over a date range.

        Returns the list of newly created events (skips dates that already have one).
        Tasks without start_time/end_time become whole-day events.
        """
        task = self.get_task(task_id)
        if not task:
            return []

        # Parent/abstract tasks don't generate events — only leaf tasks do
        if task.subtasks:
            return []

        freq = task.recurrence_frequency.value if hasattr(task.recurrence_frequency, "value") else str(task.recurrence_frequency)

        # Clamp range to task's own date range
        effective_start = max(from_date, task.start_date) if task.start_date else from_date
        effective_end = min(to_date, task.end_date) if task.end_date else to_date

        # Collect existing event dates for this task
        existing_events = self.db.find_all(Event, filters={"task_id": task_id})
        existing_dates = {e.event_date for e in existing_events}

        dates_to_create: list[date] = []
        current = effective_start

        if freq == "none":
            # One-time: only on start_date (or from_date if no start_date)
            target = task.start_date or from_date
            if effective_start <= target <= effective_end:
                dates_to_create = [target]
        elif freq == "daily":
            interval = task.recurrence_interval or 1
            while current <= effective_end:
                dates_to_create.append(current)
                current += timedelta(days=interval)
        elif freq == "weekly":
            day_nums = task.recurrence_days_list
            while current <= effective_end:
                if current.weekday() in day_nums:
                    dates_to_create.append(current)
                current += timedelta(days=1)
        elif freq == "monthly":
            # Same day-of-month each month
            day = (task.start_date or from_date).day
            current = effective_start.replace(day=min(day, 28))
            while current <= effective_end:
                dates_to_create.append(current)
                # Advance by interval months
                month = current.month + (task.recurrence_interval or 1)
                year = current.year + (month - 1) // 12
                month = ((month - 1) % 12) + 1
                current = current.replace(year=year, month=month, day=min(day, 28))
        elif freq == "yearly":
            day = (task.start_date or from_date).day
            month = (task.start_date or from_date).month
            year = effective_start.year
            while True:
                try:
                    d = date(year, month, day)
                except ValueError:
                    d = date(year, month, 28)
                if d > effective_end:
                    break
                if d >= effective_start:
                    dates_to_create.append(d)
                year += task.recurrence_interval or 1

        # Filter out already-existing dates
        dates_to_create = [d for d in dates_to_create if d not in existing_dates]

        created = []
        for d in dates_to_create:
            ev_id = self.db.generate_new_id(Event)
            event = Event(
                id=ev_id,
                task_id=task_id,
                event_date=d,
                start_time=task.start_time,
                end_time=task.end_time,
            )
            event = self.db.insert(event)
            if event:
                created.append(event)

        return created

    # ── Tag Management ─────────────────────────────────────────────────
    def _set_task_tags(self, task_id: str, tag_ids: list[str]) -> None:
        """Replace all tags on a task with the given tag IDs."""
        session = self.db.get_session()
        try:
            existing = session.query(TaskTag).filter_by(task_id=task_id).all()
            for tt in existing:
                session.delete(tt)
            for tag_id in tag_ids:
                new_id = self.db.generate_new_id(TaskTag, session=session)
                tt = TaskTag(id=new_id, task_id=task_id, tag_id=tag_id)
                session.add(tt)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to set tags: {e}")
        finally:
            session.close()

    def add_tag_to_task(self, task_id: str, tag_id: str) -> bool:
        """Add a single tag to a task."""
        session = self.db.get_session()
        try:
            existing = session.query(TaskTag).filter_by(
                task_id=task_id, tag_id=tag_id
            ).first()
            if existing:
                return True
            new_id = self.db.generate_new_id(TaskTag, session=session)
            tt = TaskTag(id=new_id, task_id=task_id, tag_id=tag_id)
            session.add(tt)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to add tag: {e}")
            return False
        finally:
            session.close()

    def remove_tag_from_task(self, task_id: str, tag_id: str) -> bool:
        """Remove a single tag from a task."""
        session = self.db.get_session()
        try:
            tt = session.query(TaskTag).filter_by(
                task_id=task_id, tag_id=tag_id
            ).first()
            if not tt:
                return False
            session.delete(tt)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to remove tag: {e}")
            return False
        finally:
            session.close()
