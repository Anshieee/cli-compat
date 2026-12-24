"""Read an argparse parser.

argparse has no public way to list a parser's options, so this relies on `_actions`. Keep every use
of argparse's private names in this file.
"""

from __future__ import annotations

import argparse

from cli_compat._model import Argument, Command, Option, plain


def read_argparse(parser: argparse.ArgumentParser) -> Command:
    command = Command()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, subparser in action.choices.items():
                command.commands[name] = read_argparse(subparser)
            continue
        low, high = _value_count(action.nargs)
        default = None if action.default is argparse.SUPPRESS else plain(action.default)
        choices = None if action.choices is None else [plain(choice) for choice in action.choices]
        if action.option_strings:
            command.options.append(
                Option(
                    name=action.dest,
                    spellings=list(action.option_strings),
                    required=action.required,
                    min_values=low,
                    max_values=high,
                    default=default,
                    choices=choices,
                )
            )
        else:
            command.arguments.append(Argument(action.dest, low, high, default, choices))
    return command


def _value_count(nargs: int | str | None) -> tuple[int, int | None]:
    if nargs is None:
        return 1, 1
    if isinstance(nargs, int):
        return nargs, nargs
    if nargs == argparse.OPTIONAL:
        return 0, 1
    if nargs == argparse.ONE_OR_MORE:
        return 1, None
    # "*" and argparse.REMAINDER
    return 0, None
