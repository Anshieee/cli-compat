"""Read a Click command or a Typer app.

Newer versions of Typer carry their own copy of Click, so nothing here imports Click or checks for
its classes. It looks at what the objects offer instead.
"""

from __future__ import annotations

import sys
from enum import Enum
from typing import Any

from cli_compat._model import Argument, Command, Option, plain, plain_choices


def is_typer(program: Any) -> bool:
    return "typer" in sys.modules and isinstance(program, sys.modules["typer"].Typer)


def is_click(program: Any) -> bool:
    return all(hasattr(program, name) for name in ("get_params", "make_context", "context_class"))


def read_typer(app: Any) -> Command:
    from typer.main import get_command

    return read_click(get_command(app))


def read_click(program: Any, name: str | None = None, parent: Any = None) -> Command:
    # A context is needed to list things, and making one doesn't run anything. Its settings can
    # come from the parent, such as the spellings of --help.
    settings = program.context_settings
    context = program.context_class(program, info_name=name, parent=parent, **settings)
    command = Command(hidden=bool(getattr(program, "hidden", False)))
    for parameter in program.get_params(context):
        if parameter.param_type_name == "option":
            option = _option(parameter)
            if option.name == "help" and set(option.spellings) == set(context.help_option_names):
                # Click 8.2.0 lists these in a random order.
                option.spellings = list(context.help_option_names)
            command.options.append(option)
        else:
            low, high = _argument_count(parameter)
            command.arguments.append(
                Argument(parameter.name, low, high, _default(parameter), _choices(parameter))
            )
    if hasattr(program, "list_commands"):
        command.needs_command = not getattr(program, "invoke_without_command", False)
        seen: dict[int, Command] = {}
        for subname in program.list_commands(context):
            subcommand = program.get_command(context, subname)
            if subcommand is None:
                continue
            if id(subcommand) in seen:
                seen[id(subcommand)].aliases.append(subname)
            else:
                read = read_click(subcommand, subname, context)
                seen[id(subcommand)] = command.commands[subname] = read
    return command


def _option(parameter: Any) -> Option:
    default = _default(parameter)
    low = high = parameter.nargs
    if parameter.is_flag or parameter.count:
        low = high = 0
        flag_value = getattr(parameter, "flag_value", None)
        if parameter.is_flag and default is True and isinstance(flag_value, str):
            default = flag_value  # What `default=True` means depends on the version of Click.
    elif getattr(parameter, "_flag_needs_value", False):
        low = 0
    # A script has nobody to answer a prompt, so an option that prompts has to be given.
    prompts = bool(parameter.prompt) and parameter.prompt_required
    return Option(
        # Click 8.2 and later use a private name for the help option it adds.
        name="help" if parameter.name == "_click_default_help" else parameter.name,
        spellings=[*parameter.opts, *parameter.secondary_opts],
        required=prompts or _has_to_be_given(parameter),
        repeatable=bool(parameter.multiple or parameter.count),
        min_values=low,
        max_values=high,
        default=default,
        choices=_choices(parameter),
        hidden=bool(parameter.hidden),
    )


def _has_to_be_given(parameter: Any) -> bool:
    if not parameter.required:
        return False
    # A default is enough for something that is required. In Click 8.3 and later that includes a
    # default of None, unless a list is needed.
    default = parameter.default
    if default is None and (parameter.nargs == -1 or getattr(parameter, "multiple", False)):
        return True
    return bool(parameter.value_is_missing(default))


def _argument_count(parameter: Any) -> tuple[int, int | None]:
    required = _has_to_be_given(parameter)
    if parameter.nargs == -1:
        return int(required), None
    return (parameter.nargs if required else 0), parameter.nargs


def _default(parameter: Any) -> Any:
    default = parameter.default
    # Click's mark for "no default" is private, and other versions use None.
    if default is None or type(default).__name__ == "Sentinel":
        return None
    if _choices(parameter) is None:
        return plain(default)
    if parameter.multiple and isinstance(default, list | tuple):
        return [_choice(parameter, item) for item in default]
    return _choice(parameter, default)


def _choices(parameter: Any) -> list[Any] | None:
    descriptor = getattr(parameter, "type_descriptor", None)  # Typer with its own copy of Click
    choices = getattr(descriptor or parameter.type, "choices", None)
    if choices is None:
        return None
    return plain_choices([_choice(parameter, choice) for choice in choices])


def _choice(parameter: Any, choice: Any) -> Any:
    """What a user types for a choice: an enum's value in Typer, but its name in Click."""
    if isinstance(choice, Enum) and not type(parameter).__module__.startswith("typer."):
        return choice.name
    return plain(choice)
