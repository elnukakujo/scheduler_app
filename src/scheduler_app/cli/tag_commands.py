"""CLI commands for tag management."""

import questionary
from questionary import Style
from ..services.tag import TagService
from ..schemas import TagSchema
from ..utils.display import (
    display_tags_table,
    print_success,
    print_error,
    print_warning,
    print_header,
)
from ..utils.helpers import validate_hex_color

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


def tag_menu() -> None:
    """Main tag management menu."""
    tag_service = TagService()

    while True:
        try:
            print_header("Tag Management")
            action = questionary.select(
                "What would you like to do?",
                choices=[
                    "🏷️   List tags",
                    "➕  Create tag",
                    "✏️   Edit tag",
                    "🗑️   Delete tag",
                    "⬅️   Back to main menu",
                ],
                style=prompt_style,
            ).ask()

            if action is None or "Back" in action:
                break
            elif "List" in action:
                _list_tags(tag_service)
            elif "Create" in action:
                _create_tag(tag_service)
            elif "Edit" in action:
                _edit_tag(tag_service)
            elif "Delete" in action:
                _delete_tag(tag_service)
        except KeyboardInterrupt:
            break


def _list_tags(service: TagService) -> None:
    """List all tags."""
    tags = service.list_tags()
    display_tags_table(tags)


def _create_tag(service: TagService) -> None:
    """Create a new tag interactively."""
    name = questionary.text(
        "Tag name:",
        validate=lambda n: len(n.strip()) > 0 or "Name is required",
        style=prompt_style,
    ).ask()
    if name is None:
        return

    color = questionary.text(
        "Hex color (e.g. #3B82F6):",
        default="#6B7280",
        validate=lambda c: validate_hex_color(c) or "Invalid hex color",
        style=prompt_style,
    ).ask()
    if color is None:
        return

    tag = service.create_tag(TagSchema(name=name, color=color))
    if tag:
        print_success(f"Tag created: {tag.name} ({tag.id})")
    else:
        print_error("Failed to create tag (name may already exist).")


def _edit_tag(service: TagService) -> None:
    """Edit an existing tag."""
    tag = _select_tag(service, "Select a tag to edit:")
    if not tag:
        return

    fields = questionary.checkbox(
        "Which fields to edit?",
        choices=["Name", "Color"],
        style=prompt_style,
    ).ask()
    if not fields:
        return

    name = color = None

    if "Name" in fields:
        name = questionary.text(
            "New name:",
            default=tag.name,
            style=prompt_style,
        ).ask()

    if "Color" in fields:
        color = questionary.text(
            "New hex color:",
            default=tag.color,
            validate=lambda c: validate_hex_color(c) or "Invalid hex color",
            style=prompt_style,
        ).ask()

    tag_data = {"name": tag.name, "color": tag.color}
    if name is not None:
        tag_data["name"] = name
    if color is not None:
        tag_data["color"] = color

    updated = service.update_tag(tag.id, TagSchema(**tag_data))
    if updated:
        print_success(f"Tag updated: {updated.name}")
    else:
        print_error("Failed to update tag.")


def _delete_tag(service: TagService) -> None:
    """Delete a tag."""
    tag = _select_tag(service, "Select a tag to delete:")
    if not tag:
        return

    task_count = len(tag.tasks) if hasattr(tag, "tasks") else 0
    warning = f"Delete tag '{tag.name}'?"
    if task_count:
        warning += f" It is used on {task_count} task(s)."

    confirm = questionary.confirm(
        warning,
        default=False,
        style=prompt_style,
    ).ask()

    if confirm:
        if service.delete_tag(tag.id):
            print_success(f"Deleted tag: {tag.name}")
        else:
            print_error("Failed to delete tag.")


def _select_tag(service: TagService, prompt: str = "Select a tag:"):
    """Helper to pick a tag from a list."""
    tags = service.list_tags()
    if not tags:
        print_warning("No tags found.")
        return None

    choices = [f"{t.name} ({t.id})" for t in tags]
    selected = questionary.select(
        prompt,
        choices=choices,
        style=prompt_style,
    ).ask()
    if selected is None:
        return None

    tag_id = selected.split("(")[-1].rstrip(")")
    return service.get_tag_by_id(tag_id)
