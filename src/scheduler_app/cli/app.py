"""Main CLI application entry point."""

import questionary
from questionary import Style

from ..core.database import init_database
from ..utils.display import print_header, print_info, console
from .task_commands import task_menu
from .tag_commands import tag_menu
from .agenda_commands import agenda_menu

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


def run_app() -> None:
    """Launch the interactive scheduler CLI."""
    # Initialize the database
    init_database()

    while True:
        try:
            print_header("📅 Scheduler App")
            action = questionary.select(
                "Main Menu — choose a section:",
                choices=[
                    "📋  Tasks",
                    "📅  Agenda",
                    "🏷️   Tags",
                    "🚪  Exit",
                ],
                style=prompt_style,
            ).ask()

            if action is None or "Exit" in action:
                console.print()
                print_info("Goodbye! 👋")
                console.print()
                break
            elif "Tasks" in action:
                task_menu()
            elif "Agenda" in action:
                agenda_menu()
            elif "Tags" in action:
                tag_menu()
        except KeyboardInterrupt:
            console.print()
            print_info("Goodbye! 👋")
            console.print()
            break
