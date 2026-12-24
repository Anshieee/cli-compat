"""Find the program that a target such as `package.module:parser` points to."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import inspect
import os
import sys
from typing import Any
from unittest import mock

from cli_compat._argparse import call_until_parsing, read_argparse
from cli_compat._click import is_click, is_typer, read_click, read_typer
from cli_compat._model import CliCompatError, Snapshot


def take_snapshot(target: str) -> Snapshot:
    # Anything the program prints must not get mixed up with our own output, and it must not take
    # our arguments for its own.
    with (
        contextlib.redirect_stdout(sys.stderr),
        mock.patch.object(sys, "argv", [target.partition(":")[0]]),
    ):
        program = _find(target)
        if isinstance(program, argparse.ArgumentParser):
            return Snapshot(target, "argparse", read_argparse(program))
        # Listing a program's commands can run its code too, if it loads them when needed.
        if is_typer(program):
            read = _attempt(f"read {target}", lambda: read_typer(program))
            return Snapshot(target, "typer", read)
        if is_click(program):
            read = _attempt(f"read {target}", lambda: read_click(program))
            return Snapshot(target, "click", read)
    if inspect.isroutine(program):
        raise CliCompatError(
            f"{target} is a function. If it builds an argparse parser, use '{target}()' to call it."
        )
    if target.endswith("()") and program is None:
        raise CliCompatError(f"{target} returned nothing and didn't use an argparse parser.")
    raise CliCompatError(
        f"{target} is of type {type(program).__name__}. "
        "It should be an argparse parser, a Click command or a Typer app."
    )


def _find(target: str) -> Any:
    path, call = target.removesuffix("()"), target.endswith("()")
    module_name, colon, object_name = path.partition(":")
    if not (module_name and colon and object_name):
        raise CliCompatError(f"'{target}' isn't a target. Write it as package.module:object.")

    if module_name.endswith(".py") or "/" in module_name or "\\" in module_name:
        dotted = module_name.removesuffix(".py").replace("\\", "/").strip("./").replace("/", ".")
        raise CliCompatError(
            f"'{module_name}' is a file. Write it as a module, such as {dotted}:{object_name}."
        )

    # Programs in the current folder can be imported, as with `python -m`.
    if os.getcwd() not in sys.path:
        sys.path.insert(0, os.getcwd())
    try:
        found = _attempt(f"import {module_name}", lambda: importlib.import_module(module_name))
    except CliCompatError as error:
        missing = error.__cause__
        # Not when the program was found, and something that it imports is missing.
        if isinstance(missing, ModuleNotFoundError) and f"{module_name}.".startswith(
            f"{missing.name}."
        ):
            raise CliCompatError(
                f"{error}. Run this from the folder that holds it ({os.getcwd()} doesn't), or "
                "install your program first, for example with 'pip install -e .'."
            ) from None
        raise
    for part in object_name.split("."):
        try:
            found = getattr(found, part)
        except AttributeError:
            raise CliCompatError(f"{module_name} has no '{object_name}'.") from None
    if call:
        if not callable(found):
            raise CliCompatError(f"{path} can't be called. Leave out the '()'.")
        if is_click(found) or is_typer(found):
            # Calling one of these runs the program.
            raise CliCompatError(f"{path} is the program itself. Leave out the '()'.")
        function = found
        found = _attempt(f"call {target}", lambda: call_until_parsing(function))
    return found


def _attempt(what: str, action: Any) -> Any:
    try:
        return action()
    except SystemExit as error:
        raise CliCompatError(f"Couldn't {what}: it exited with {error.code!r}.") from error
    except Exception as error:
        raise CliCompatError(f"Couldn't {what}: {type(error).__name__}: {error}") from error
