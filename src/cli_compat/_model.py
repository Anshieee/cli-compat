"""What a command line program accepts, in a form that doesn't depend on the framework."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

FORMAT = 1


class CliCompatError(Exception):
    """Something the user can fix. The message is shown without a traceback."""


@dataclass
class Option:
    name: str
    """The name the program uses for it, such as `dry_run`."""
    spellings: list[str]
    """Everything a user can type for it, such as `-n` and `--dry-run`."""
    required: bool = False
    min_values: int = 1
    max_values: int | None = 1
    """None means there is no limit."""
    default: Any = None
    choices: list[Any] | None = None


@dataclass
class Argument:
    name: str
    min_values: int = 1
    max_values: int | None = 1
    default: Any = None
    choices: list[Any] | None = None


@dataclass
class Command:
    options: list[Option] = field(default_factory=list)
    arguments: list[Argument] = field(default_factory=list)
    commands: dict[str, Command] = field(default_factory=dict)
    """Subcommands by name. An alias is a separate entry, because users can type it."""


@dataclass
class Snapshot:
    target: str
    framework: str
    program: Command

    def to_json(self) -> str:
        return json.dumps({"format": FORMAT, **asdict(self)}, indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Snapshot:
        try:
            data = json.loads(text)
        except ValueError as error:
            raise CliCompatError(f"it isn't valid JSON ({error})") from None
        if not isinstance(data, dict) or "format" not in data:
            raise CliCompatError("it isn't a cli-compat snapshot")
        if data["format"] != FORMAT:
            raise CliCompatError(
                f"it uses snapshot format {data['format']}, and this version reads format {FORMAT}"
            )
        try:
            return cls(data["target"], data["framework"], _command(data["program"]))
        except (AttributeError, KeyError, TypeError) as error:
            raise CliCompatError(f"part of it is missing or damaged ({error})") from None


def _command(data: dict[str, Any]) -> Command:
    return Command(
        options=[Option(**option) for option in data["options"]],
        arguments=[Argument(**argument) for argument in data["arguments"]],
        commands={name: _command(command) for name, command in data["commands"].items()},
    )


def plain(value: Any) -> Any:
    """Turn a default or a choice into something JSON can hold and that is the same on every run."""
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, list | tuple):
        return [plain(item) for item in value]
    # Never a repr: it can hold a memory address or a folder on this computer.
    return {"type": f"{type(value).__module__}.{type(value).__qualname__}"}
