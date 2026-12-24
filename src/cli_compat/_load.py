"""Find the program that a target such as `package.module:parser` points to."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import inspect
import os
import sys
from typing import Any

from cli_compat._argparse import read_argparse
from cli_compat._model import CliCompatError, Snapshot


def take_snapshot(target: str) -> Snapshot:
    program = _find(target)
    if isinstance(program, argparse.ArgumentParser):
        return Snapshot(target, "argparse", read_argparse(program))
    if inspect.isroutine(program):
        raise CliCompatError(
            f"{target} is a function. If it returns the parser, use '{target}()' to call it."
        )
    raise CliCompatError(
        f"{target} is of type {type(program).__name__}, not argparse.ArgumentParser. "
        "Click and Typer aren't supported yet."
    )


def _find(target: str) -> Any:
    path, call = target.removesuffix("()"), target.endswith("()")
    module_name, colon, object_name = path.partition(":")
    if not (module_name and colon and object_name):
        raise CliCompatError(f"'{target}' isn't a target. Write it as package.module:object.")

    # Programs in the current folder can be imported, as with `python -m`.
    if os.getcwd() not in sys.path:
        sys.path.insert(0, os.getcwd())
    # Anything the program prints must not get mixed up with our own output.
    with contextlib.redirect_stdout(sys.stderr):
        found = _attempt(f"import {module_name}", lambda: importlib.import_module(module_name))
        for part in object_name.split("."):
            try:
                found = getattr(found, part)
            except AttributeError:
                raise CliCompatError(f"{module_name} has no '{object_name}'.") from None
        if call:
            if not callable(found):
                raise CliCompatError(f"{path} can't be called. Leave out the '()'.")
            found = _attempt(f"call {target}", found)
    return found


def _attempt(what: str, action: Any) -> Any:
    try:
        return action()
    except SystemExit as error:
        raise CliCompatError(f"Couldn't {what}: it exited with {error.code!r}.") from error
    except Exception as error:
        raise CliCompatError(f"Couldn't {what}: {type(error).__name__}: {error}") from error
