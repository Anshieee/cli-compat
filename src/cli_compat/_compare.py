"""Compare two versions of a program."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from cli_compat._model import Command

Level = Literal["breaking", "addition"]


@dataclass(frozen=True)
class Change:
    level: Level
    rule: str
    command: str
    """The subcommand it is in, such as `remote add`, or an empty string for the program itself."""
    message: str


def compare(old: Command, new: Command, command: str = "") -> list[Change]:
    changes = []

    def add(level: Level, rule: str, message: str) -> None:
        changes.append(Change(level, rule, command, message))

    old_spellings = {spelling for option in old.options for spelling in option.spellings}
    new_spellings = {spelling for option in new.options for spelling in option.spellings}
    for option in old.options:
        for spelling in option.spellings:
            if spelling not in new_spellings:
                add("breaking", "option-removed", f"{spelling} was removed")
    for option in new.options:
        added = [spelling for spelling in option.spellings if spelling not in old_spellings]
        if option.required and added == option.spellings:
            add("breaking", "required-option-added", f"{' / '.join(added)} is new and required")
        else:
            for spelling in added:
                add("addition", "option-added", f"{spelling} was added")

    for name in old.commands:
        if name not in new.commands:
            add("breaking", "command-removed", f"the command '{name}' was removed")
    for name, subcommand in new.commands.items():
        if name in old.commands:
            changes += compare(old.commands[name], subcommand, f"{command} {name}".strip())
        else:
            add("addition", "command-added", f"the command '{name}' was added")
    return changes
