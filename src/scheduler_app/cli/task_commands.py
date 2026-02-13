"""CLI commands for task management."""

import questionary
from questionary import Style
from pydantic import ValidationError

from ..services.task import TaskService
from ..services.tag import TagService
from ..schemas import TaskSchema, TagSchema
from ..utils.display import (
    display_tasks_table,
    display_task_detail,
    print_success,
    print_error,
    print_warning,
    print_header,
)
from ..utils.helpers import (
    WEEKDAY_FULL,
    parse_date,
    parse_time,
    task_to_payload,
    validate_hex_color,
)

# Questionary styling
prompt_style = Style([
    ("qmark", "fg:magenta bold"),
    ("question", "fg:white bold"),
    ("answer", "fg:cyan bold"),
    ("pointer", "fg:magenta bold"),
    ("highlighted", "fg:magenta bold"),
    ("selected", "fg:cyan"),
    ("separator", "fg:magenta"),
    ("instruction", "fg:white"),
])

RECURRENCE_CHOICES = ["none", "daily", "weekly", "monthly", "yearly"]


def task_menu() -> None:
    """Main task management menu."""
    task_service = TaskService()

    while True:
        try:
            print_header("Task Management")
            action = questionary.select(
                "What would you like to do?",
                choices=[
                    "📋  List tasks",
                    "🔍  View task details",
                    "➕  Create task",
                    "✏️   Edit task",
                    "✅  Complete task",
                    "🏷️   Manage task tags",
                    "️   Delete task",
                    "⬅️   Back to main menu",
                ],
                style=prompt_style,
            ).ask()

            if action is None or "Back" in action:
                break
            elif "List" in action:
                _list_tasks(task_service)
            elif "View" in action:
                _view_task(task_service)
            elif "Create" in action:
                _create_task(task_service)
            elif "Edit" in action:
                _edit_task(task_service)
            elif "Complete" in action:
                _complete_task(task_service)
            elif "Manage task tags" in action:
                _manage_task_tags(task_service)
            elif "Delete" in action:
                _delete_task(task_service)
        except KeyboardInterrupt:
            break


def _list_tasks(service: TaskService) -> None:
    """List tasks with optional filters."""
    filter_choice = questionary.select(
        "Filter tasks by:",
        choices=["All", "Parent tasks only", "Status", "Priority", "Tag"],
        style=prompt_style,
    ).ask()

    if filter_choice is None:
        return

    status = None
    priority = None
    parent_only = False
    tag_ids = None

    if filter_choice == "Parent tasks only":
        parent_only = True
    elif filter_choice == "Status":
        status = questionary.select(
            "Select status:",
            choices=["todo", "in_progress", "completed"],
            style=prompt_style,
        ).ask()
        if status is None:
            return
    elif filter_choice == "Priority":
        priority = questionary.select(
            "Select priority:",
            choices=["high", "medium", "low"],
            style=prompt_style,
        ).ask()
        if priority is None:
            return
    elif filter_choice == "Tag":
        tag_service = TagService()
        all_tags = tag_service.list_tags()
        if not all_tags:
            print_warning("No tags exist yet.")
            return
        selected = questionary.checkbox(
            "Select tags to filter by:",
            choices=[f"{t.name} ({t.id})" for t in all_tags],
            style=prompt_style,
        ).ask()
        if not selected:
            return
        tag_ids = [s.split("(")[-1].rstrip(")") for s in selected]

    tasks = service.list_tasks(status=status, priority=priority, parent_only=parent_only, tag_ids=tag_ids)
    display_tasks_table(tasks)


def _view_task(service: TaskService) -> None:
    """View a single task in detail."""
    task = _select_task(service, "Select a task to view:")
    if task:
        display_task_detail(task)


def _create_task(service: TaskService) -> None:
    """Interactive task creation with scheduling, inline subtasks, and inline tags."""
    task = _create_single_task(service)
    if not task:
        return

    # ── Inline subtask creation loop ────────────────────────────────
    while True:
        add_subtask = questionary.confirm(
            "Add a subtask?",
            default=False,
            style=prompt_style,
        ).ask()
        if not add_subtask:
            break

        subtask = _create_single_task(service, parent_id=task.id, parent_title=task.title)
        if subtask:
            print_success(f"  Subtask added: {subtask.title} ({subtask.id})")


def _create_single_task(
    service: TaskService,
    parent_id: str | None = None,
    parent_title: str | None = None,
) -> None:
    """Create one task (used for both top-level and subtask creation)."""
    if parent_title:
        print_header(f"New subtask of '{parent_title}'")

    title = questionary.text(
        "Task title:",
        validate=lambda t: len(t.strip()) > 0 or "Title is required",
        style=prompt_style,
    ).ask()
    if title is None:
        return None

    description = questionary.text(
        "Description (optional):",
        style=prompt_style,
    ).ask()

    priority = questionary.select(
        "Priority:",
        choices=["medium", "high", "low"],
        style=prompt_style,
    ).ask()
    if priority is None:
        return None

    # ── Scheduling ──────────────────────────────────────────────────
    add_schedule = questionary.confirm(
        "Add a schedule (times & recurrence)?",
        default=False,
        style=prompt_style,
    ).ask()

    start_time = end_time = start_date = end_date = None
    recurrence_frequency = "none"
    recurrence_interval = 1
    recurrence_days = None

    if add_schedule:
        start_time, end_time = _prompt_times()
        start_date, end_date = _prompt_dates()
        recurrence_frequency, recurrence_interval, recurrence_days = _prompt_recurrence()

    # ── Tags (select existing or create new) ────────────────────────
    tags = _prompt_tags()

    # ── Parent task (only for top-level tasks) ──────────────────────
    if parent_id is None:
        has_parent = questionary.confirm(
            "Is this a subtask of another task?",
            default=False,
            style=prompt_style,
        ).ask()
        if has_parent:
            parent_task = _select_task(service=TaskService(), prompt="Select parent task:")
            if parent_task:
                parent_id = parent_task.id

    try:
        schema = TaskSchema(
            title=title,
            description=description if description else None,
            priority=priority,
            start_time=start_time,
            end_time=end_time,
            start_date=start_date,
            end_date=end_date,
            recurrence_frequency=recurrence_frequency,
            recurrence_interval=recurrence_interval,
            parent_id=parent_id,
            tags=tags if tags else None,
        )
    except (ValueError, ValidationError) as e:
        print_error(str(e))
        return None

    task = service.create_task(schema)
    if task:
        print_success(f"Task created: {task.title} ({task.id})")
        return task
    else:
        print_error("Failed to create task.")
        return None


def _edit_task(service: TaskService) -> None:
    """Edit an existing task using a select-based loop."""
    task = _select_task(service, "Select a task to edit:")
    if not task:
        return

    display_task_detail(task)

    updates: dict = {}
    new_tags = None

    field_choices = [
        "Title",
        "Description",
        "Status",
        "Priority",
        "Schedule (times)",
        "Date range",
        "Recurrence",
        "Tags",
        "✅ Save changes",
        "❌ Cancel",
    ]

    while True:
        field = questionary.select(
            "Select a field to edit:",
            choices=field_choices,
            style=prompt_style,
        ).ask()

        if field is None or "Cancel" in field:
            return

        if "Save" in field:
            break

        if field == "Title":
            val = questionary.text(
                "New title:",
                default=updates.get("title", task.title),
                style=prompt_style,
            ).ask()
            if val is not None:
                updates["title"] = val

        elif field == "Description":
            val = questionary.text(
                "New description:",
                default=updates.get("description", task.description or ""),
                style=prompt_style,
            ).ask()
            if val is not None:
                updates["description"] = val

        elif field == "Status":
            current = updates.get(
                "status",
                task.status.value if hasattr(task.status, "value") else str(task.status),
            )
            val = questionary.select(
                "New status:",
                choices=["todo", "in_progress", "completed"],
                default=current,
                style=prompt_style,
            ).ask()
            if val is not None:
                updates["status"] = val

        elif field == "Priority":
            current = updates.get(
                "priority",
                task.priority.value if hasattr(task.priority, "value") else str(task.priority),
            )
            val = questionary.select(
                "New priority:",
                choices=["high", "medium", "low"],
                default=current,
                style=prompt_style,
            ).ask()
            if val is not None:
                updates["priority"] = val

        elif field == "Schedule (times)":
            start_time, end_time = _prompt_times(
                default_start=task.start_time,
                default_end=task.end_time,
            )
            if start_time is not None:
                updates["start_time"] = start_time
            if end_time is not None:
                updates["end_time"] = end_time

        elif field == "Date range":
            start_date, end_date = _prompt_dates(
                default_start=task.start_date,
                default_end=task.end_date,
            )
            if start_date is not None:
                updates["start_date"] = start_date
            if end_date is not None:
                updates["end_date"] = end_date

        elif field == "Recurrence":
            freq, interval, days = _prompt_recurrence(
                default_freq=task.recurrence_frequency.value if hasattr(task.recurrence_frequency, "value") else "none",
                default_interval=task.recurrence_interval or 1,
                default_days=task.recurrence_days_list if hasattr(task, "recurrence_days_list") else None,
            )
            if freq is not None:
                updates["recurrence_frequency"] = freq
            if interval is not None:
                updates["recurrence_interval"] = interval
            if days is not None:
                updates["recurrence_days"] = days

        elif field == "Tags":
            new_tags = _prompt_tags(
                current_tags=[tt for tt in (task.tags or []) if tt.tag],
            )

    if not updates and new_tags is None:
        print_warning("No changes made.")
        return

    merged = task_to_payload(task)
    merged.update(updates)

    if new_tags is not None:
        merged["tags"] = new_tags

    # Remove fields not in TaskSchema
    schema_fields = {
        "title", "description", "status", "priority", "start_date", "end_date",
        "start_time", "end_time", "recurrence_frequency", "recurrence_interval",
        "parent_id", "tags",
    }
    schema_data = {k: v for k, v in merged.items() if k in schema_fields}

    try:
        schema = TaskSchema(**schema_data)
    except (ValueError, ValidationError) as e:
        print_error(str(e))
        return

    updated = service.update_task(task.id, schema)
    if updated:
        print_success(f"Task updated: {updated.title}")
    else:
        print_error("Failed to update task.")


def _complete_task(service: TaskService) -> None:
    """Mark a task as completed."""
    tasks = service.list_tasks(show_completed=False)
    if not tasks:
        print_warning("No incomplete tasks.")
        return

    choices = [f"{t.title} ({t.id})" for t in tasks]
    selected = questionary.select(
        "Select task to complete:",
        choices=choices,
        style=prompt_style,
    ).ask()
    if selected is None:
        return

    task_id = selected.split("(")[-1].rstrip(")")
    result = service.complete_task(task_id)
    if result:
        print_success(f"Task completed: {result.title}")
    else:
        print_error("Failed to complete task.")


def _manage_task_tags(service: TaskService) -> None:
    """Add/remove tags on a task."""
    task = _select_task(service, "Select a task to manage tags:")
    if not task:
        return

    tag_service = TagService()
    all_tags = tag_service.list_tags()
    if not all_tags:
        print_warning("No tags exist. Create tags first.")
        return

    action = questionary.select(
        "What would you like to do?",
        choices=["Add tag", "Remove tag", "Back"],
        style=prompt_style,
    ).ask()

    if action is None or action == "Back":
        return

    if action == "Add tag":
        # Filter out already-assigned tags
        current_tag_ids = {tt.tag_id for tt in task.tags} if task.tags else set()
        available = [t for t in all_tags if t.id not in current_tag_ids]
        if not available:
            print_warning("All tags already assigned.")
            return

        selected = questionary.checkbox(
            "Select tags to add:",
            choices=[f"{t.name} ({t.id})" for t in available],
            style=prompt_style,
        ).ask()
        if selected:
            new_tag_ids = {s.split("(")[-1].rstrip(")") for s in selected}
            all_task_tag_ids = current_tag_ids | new_tag_ids
            tags = [TagSchema(name=t.name, color=t.color) for t in all_tags if t.id in all_task_tag_ids]

            merged = task_to_payload(task)
            schema_fields = {
                "title", "description", "status", "priority", "start_date", "end_date",
                "start_time", "end_time", "recurrence_frequency", "recurrence_interval",
                "parent_id",
            }
            schema_data = {k: v for k, v in merged.items() if k in schema_fields}
            schema_data["tags"] = tags

            try:
                schema = TaskSchema(**schema_data)
                result = service.update_task(task.id, schema)
                if result:
                    print_success("Tags added.")
                else:
                    print_error("Failed to update task tags.")
            except (ValueError, ValidationError) as e:
                print_error(str(e))

    elif action == "Remove tag":
        if not task.tags:
            print_warning("No tags on this task.")
            return

        current_tag_ids = {tt.tag_id for tt in task.tags} if task.tags else set()
        tag_names = []
        for tt in task.tags:
            if tt.tag:
                tag_names.append(f"{tt.tag.name} ({tt.tag_id})")
        if not tag_names:
            print_warning("No tags on this task.")
            return

        selected = questionary.checkbox(
            "Select tags to remove:",
            choices=tag_names,
            style=prompt_style,
        ).ask()
        if selected:
            remove_tag_ids = {s.split("(")[-1].rstrip(")") for s in selected}
            remaining_tag_ids = current_tag_ids - remove_tag_ids
            tags = [TagSchema(name=t.name, color=t.color) for t in all_tags if t.id in remaining_tag_ids]

            merged = task_to_payload(task)
            schema_fields = {
                "title", "description", "status", "priority", "start_date", "end_date",
                "start_time", "end_time", "recurrence_frequency", "recurrence_interval",
                "parent_id",
            }
            schema_data = {k: v for k, v in merged.items() if k in schema_fields}
            schema_data["tags"] = tags if tags else None

            try:
                schema = TaskSchema(**schema_data)
                result = service.update_task(task.id, schema)
                if result:
                    print_success("Tags removed.")
                else:
                    print_error("Failed to update task tags.")
            except (ValueError, ValidationError) as e:
                print_error(str(e))


def _delete_task(service: TaskService) -> None:
    """Delete a task."""
    task = _select_task(service, "Select a task to delete:")
    if not task:
        return

    confirm = questionary.confirm(
        f"Delete '{task.title}'? This cannot be undone.",
        default=False,
        style=prompt_style,
    ).ask()

    if confirm:
        if service.delete_task(task.id):
            print_success(f"Deleted: {task.title}")
        else:
            print_error("Failed to delete task.")


# ── Prompt helpers ─────────────────────────────────────────────────────


def _prompt_tags(current_tags=None) -> list[TagSchema]:
    """
    Prompt to select existing tags or create new ones inline.

    Args:
        current_tags: list of TaskTag associations (with .tag) for pre-selection during edit.

    Returns:
        List of TagSchema objects to assign.
    """
    tag_service = TagService()
    tag_schemas: list[TagSchema] = []

    while True:
        tags = tag_service.list_tags()
        choices = ["Skip / done"]
        if tags:
            choices.append("Select existing tags")
        choices.append("Create a new tag")

        action = questionary.select(
            "Tags:",
            choices=choices,
            style=prompt_style,
        ).ask()

        if action is None or "Skip" in action or "done" in action:
            break

        if "Select existing" in action:
            # Pre-check currently assigned tags during edit
            pre_selected = set()
            if current_tags:
                pre_selected = {tt.tag_id for tt in current_tags}

            tag_choices = [
                questionary.Choice(
                    f"{t.name} ({t.id})",
                    checked=(t.id in pre_selected),
                )
                for t in tags
            ]
            selected = questionary.checkbox(
                "Select tags:",
                choices=tag_choices,
                style=prompt_style,
            ).ask()
            if selected:
                tag_schemas = [
                    TagSchema(name=t.name, color=t.color)
                    for t in tags if f"{t.name} ({t.id})" in selected
                ]
            else:
                tag_schemas = []
            break

        if "Create a new tag" in action:
            name = questionary.text(
                "Tag name:",
                validate=lambda n: len(n.strip()) > 0 or "Name is required",
                style=prompt_style,
            ).ask()
            if not name:
                continue

            color = questionary.text(
                "Hex color (e.g. #3B82F6):",
                default="#6B7280",
                validate=lambda c: validate_hex_color(c) or "Invalid hex color",
                style=prompt_style,
            ).ask()
            if not color:
                color = "#6B7280"

            tag_schema = TagSchema(name=name, color=color)
            new_tag = tag_service.create_tag(tag_schema)
            if new_tag:
                print_success(f"Tag created: {new_tag.name} ({new_tag.id})")
                tag_schemas.append(tag_schema)
            else:
                print_warning(f"Could not create tag '{name}' (may already exist).")
                # Try to find existing by name and use it
                existing = tag_service.get_tag_by_name(name.strip())
                if existing:
                    tag_schemas.append(TagSchema(name=existing.name, color=existing.color))
                    print_success(f"Using existing tag: {existing.name} ({existing.id})")

            # Ask if they want to add more
            continue

    return tag_schemas


def _prompt_times(default_start=None, default_end=None):
    """Prompt for start_time and end_time (HH:MM format)."""
    start_default = default_start.strftime("%H:%M") if default_start else ""
    end_default = default_end.strftime("%H:%M") if default_end else ""

    start_str = questionary.text(
        "Start time (HH:MM):",
        default=start_default,
        style=prompt_style,
    ).ask()

    start_time = None
    if start_str:
        start_time = parse_time(start_str)
        if start_time is None:
            print_warning("Could not parse start time. Skipping.")
            return None, None

    end_str = questionary.text(
        "End time (HH:MM):",
        default=end_default,
        style=prompt_style,
    ).ask()

    end_time = None
    if end_str:
        end_time = parse_time(end_str)
        if end_time is None:
            print_warning("Could not parse end time. Skipping.")
            return start_time, None

    return start_time, end_time


def _prompt_dates(default_start=None, default_end=None):
    """Prompt for start_date and end_date (YYYY-MM-DD format)."""
    start_default = default_start.strftime("%Y-%m-%d") if default_start else ""
    end_default = default_end.strftime("%Y-%m-%d") if default_end else ""

    start_str = questionary.text(
        "Start date (YYYY-MM-DD, optional):",
        default=start_default,
        style=prompt_style,
    ).ask()

    start_date = None
    if start_str:
        start_date = parse_date(start_str)
        if start_date is None:
            print_warning("Could not parse start date.")

    end_str = questionary.text(
        "End date (YYYY-MM-DD, optional):",
        default=end_default,
        style=prompt_style,
    ).ask()

    end_date = None
    if end_str:
        end_date = parse_date(end_str)
        if end_date is None:
            print_warning("Could not parse end date.")

    return start_date, end_date


def _prompt_recurrence(default_freq="none", default_interval=1, default_days=None):
    """Prompt for recurrence settings."""
    frequency = questionary.select(
        "Recurrence frequency:",
        choices=RECURRENCE_CHOICES,
        default=default_freq,
        style=prompt_style,
    ).ask()
    if frequency is None:
        frequency = "none"

    interval = default_interval
    days = default_days

    if frequency != "none":
        interval_str = questionary.text(
            f"Repeat every N {frequency} intervals (default {default_interval}):",
            default=str(default_interval),
            validate=lambda v: v.isdigit() and int(v) >= 1 or "Must be a positive integer",
            style=prompt_style,
        ).ask()
        if interval_str and interval_str.isdigit():
            interval = int(interval_str)

    if frequency == "weekly":
        # Checkbox for weekday selection
        pre_selected = [WEEKDAY_FULL[d] for d in (default_days or [])]
        selected = questionary.checkbox(
            "Which days of the week?",
            choices=[
                questionary.Choice(day, checked=(day in pre_selected))
                for day in WEEKDAY_FULL
            ],
            style=prompt_style,
        ).ask()
        if selected:
            days = [WEEKDAY_FULL.index(d) for d in selected]
        else:
            days = None

    return frequency, interval, days


def _select_task(service: TaskService, prompt: str = "Select a task:"):
    """Helper to pick a task from a list."""
    tasks = service.list_tasks()
    if not tasks:
        print_warning("No tasks found.")
        return None

    choices = [f"{t.title} ({t.id})" for t in tasks]
    selected = questionary.select(
        prompt,
        choices=choices,
        style=prompt_style,
    ).ask()
    if selected is None:
        return None

    task_id = selected.split("(")[-1].rstrip(")")
    return service.get_task(task_id)
