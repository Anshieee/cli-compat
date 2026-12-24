"""Run the installed command on a small program, as a user would."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROGRAM = """
import argparse

print("printed while importing")

def build_parser():
    parser = argparse.ArgumentParser(prog="shop")
    parser.add_argument("--quiet", "-q", action="store_true")
    commands = parser.add_subparsers()
    order = commands.add_parser("order", aliases=["o"])
    order.add_argument("item", nargs="+")
    order.add_argument("--size", choices=["s", "m"], default="m")
    return parser

parser = build_parser()
number = 3
"""


def run(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "cli_compat", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    (tmp_path / "shop.py").write_text(PROGRAM, encoding="utf-8")
    result = run(tmp_path, "snapshot", "shop:parser")
    assert (result.returncode, result.stdout) == (0, "Saved shop:parser to cli-compat.json\n")
    return tmp_path


def edit(folder: Path, old: str, new: str) -> None:
    assert old in PROGRAM
    (folder / "shop.py").write_text(PROGRAM.replace(old, new), encoding="utf-8")


def test_snapshot_describes_the_program(shop: Path) -> None:
    saved = json.loads((shop / "cli-compat.json").read_text(encoding="utf-8"))
    assert (saved["format"], saved["target"], saved["framework"]) == (1, "shop:parser", "argparse")
    assert list(saved["program"]["commands"]) == ["order", "o"]
    order = saved["program"]["commands"]["order"]
    assert order["arguments"] == [
        {"name": "item", "min_values": 1, "max_values": None, "default": None, "choices": None}
    ]
    assert order["options"][-1] == {
        "name": "size",
        "spellings": ["--size"],
        "required": False,
        "min_values": 1,
        "max_values": 1,
        "default": "m",
        "choices": ["s", "m"],
    }


def test_an_unchanged_program_has_no_changes(shop: Path) -> None:
    result = run(shop, "check")
    assert (result.returncode, result.stdout) == (0, "No changes found\n")


def test_a_function_that_returns_the_parser(shop: Path) -> None:
    result = run(shop, "check", "shop:build_parser()")
    assert (result.returncode, result.stdout) == (0, "No changes found\n")


@pytest.mark.parametrize(
    ("old", "new", "code", "output"),
    [
        ('"--quiet", "-q"', '"--quiet"', 1, "breaking: -q was removed [option-removed]"),
        (
            'order.add_argument("--size", choices=["s", "m"], default="m")',
            "",
            1,
            "breaking: order: --size was removed [option-removed]\n"
            "breaking: o: --size was removed [option-removed]",
        ),
        (', aliases=["o"]', "", 1, "breaking: the command 'o' was removed [command-removed]"),
        ('"--quiet", "-q"', '"--quiet", "-q", "-s"', 0, "addition: -s was added [option-added]"),
        (
            "    return parser",
            '    commands.add_parser("refund")\n    return parser',
            0,
            "addition: the command 'refund' was added [command-added]",
        ),
        (
            "    return parser",
            '    parser.add_argument("--shop", required=True)\n    return parser',
            1,
            "breaking: --shop is new and required [required-option-added]",
        ),
    ],
)
def test_changes(shop: Path, old: str, new: str, code: int, output: str) -> None:
    edit(shop, old, new)
    result = run(shop, "check")
    assert (result.returncode, result.stdout) == (code, output + "\n")


@pytest.mark.parametrize(
    ("target", "message"),
    [
        ("shop", "isn't a target. Write it as package.module:object."),
        ("missing:parser", "Couldn't import missing: ModuleNotFoundError"),
        ("shop:nothing", "shop has no 'nothing'."),
        ("shop:number", "is of type int, not argparse.ArgumentParser."),
        ("shop:build_parser", "use 'shop:build_parser()' to call it."),
        ("shop:number()", "can't be called. Leave out the '()'."),
    ],
)
def test_a_bad_target_is_explained(shop: Path, target: str, message: str) -> None:
    result = run(shop, "check", target)
    assert result.returncode == 2
    assert result.stdout == ""
    assert message in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "it isn't valid JSON"),
        ("[]", "it isn't a cli-compat snapshot"),
        ('{"format": 99}', "it uses snapshot format 99, and this version reads format 1"),
        ('{"format": 1}', "part of it is missing or damaged"),
    ],
)
def test_a_bad_snapshot_is_explained(shop: Path, text: str, message: str) -> None:
    (shop / "cli-compat.json").write_text(text, encoding="utf-8")
    result = run(shop, "check")
    assert result.returncode == 2
    assert message in result.stderr
    assert "Traceback" not in result.stderr


def test_a_missing_snapshot_is_explained(tmp_path: Path) -> None:
    result = run(tmp_path, "check")
    assert result.returncode == 2
    assert "There is no cli-compat.json. Create it with" in result.stderr
