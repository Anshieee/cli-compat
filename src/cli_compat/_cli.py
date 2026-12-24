"""The `cli-compat` command."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from cli_compat._compare import compare
from cli_compat._load import take_snapshot
from cli_compat._model import CliCompatError, Snapshot

DEFAULT_FILE = "cli-compat.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli-compat",
        description="Find changes to a command line program that would break its users' scripts.",
        epilog="Exit codes: 0 nothing breaking, 1 breaking changes, 2 couldn't do the job.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    snapshot = commands.add_parser("snapshot", help="save what the program accepts now")
    snapshot.add_argument("target", help="where the program is, as package.module:object")
    snapshot.add_argument("-o", "--output", default=DEFAULT_FILE, help="default: %(default)s")

    check = commands.add_parser("check", help="compare the program with the saved snapshot")
    check.add_argument("target", nargs="?", help="default: the target saved in the snapshot")
    check.add_argument("--snapshot", default=DEFAULT_FILE, help="default: %(default)s")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "snapshot":
            return _snapshot(args.target, Path(args.output))
        return _check(args.target, Path(args.snapshot))
    except CliCompatError as error:
        print(f"cli-compat: {error}", file=sys.stderr)
        return 2


def _snapshot(target: str, file: Path) -> int:
    text = take_snapshot(target).to_json()
    try:
        file.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        raise CliCompatError(f"Couldn't write {file}: {error.strerror}") from None
    print(f"Saved {target} to {file}")
    return 0


def _check(target: str | None, file: Path) -> int:
    try:
        saved = Snapshot.from_json(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CliCompatError(
            f"There is no {file}. Create it with 'cli-compat snapshot package.module:object'."
        ) from None
    except (OSError, UnicodeDecodeError, CliCompatError) as error:
        raise CliCompatError(f"Couldn't read {file}: {error}") from None

    changes = compare(saved.program, take_snapshot(target or saved.target).program)
    for change in changes:
        place = f"{change.command}: " if change.command else ""
        print(f"{change.level}: {place}{change.message} [{change.rule}]")
    if not changes:
        print("No changes found")
    return 1 if any(change.level == "breaking" for change in changes) else 0
