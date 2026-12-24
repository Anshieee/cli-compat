"""Compare two past releases of a real program, and check that the findings are still the same.

    python tests/real_programs/run.py black path/to/cli_compat.whl

This downloads and imports other people's packages, so it is meant for GitHub Actions. See
`.github/workflows/real-programs.yml`. The findings were checked by hand against each project's
changelog. `docs/stress-test.md` has the results.
"""

from __future__ import annotations

import difflib
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

EXPECTED = Path(__file__).parent / "expected"
PYTHON = "3.11"


@dataclass(frozen=True)
class Program:
    old: str
    new: str
    date: str
    """Other packages are installed as they were on this day, just after the newer release."""
    targets: list[str]
    files: dict[str, str] = field(default_factory=dict)
    """Small files that are needed to reach a parser."""


# Each of Twine's commands has a parser of its own, in a function that needs arguments.
TWINE_COMMAND = """\
from twine.commands import {name}

def command():
    {name}.main([])
"""

TWINE_COMMANDS = ("upload", "check", "register")

PROGRAMS = {
    "black": Program("23.1.0", "24.1.0", "2024-01-28", ["black:main"]),
    "flask": Program("2.1.3", "2.3.0", "2023-04-26", ["flask.cli:cli"]),
    "httpie": Program("2.6.0", "3.2.0", "2022-05-06", ["httpie.cli.definition:parser"]),
    "mkdocs": Program("1.4.3", "1.6.0", "2024-04-21", ["mkdocs.__main__:cli"]),
    "twine": Program(
        "3.1.1",
        "5.1.0",
        "2024-05-17",
        ["twine.__main__:main()", *(f"twine_{name}:command()" for name in TWINE_COMMANDS)],
        {f"twine_{name}.py": TWINE_COMMAND.format(name=name) for name in TWINE_COMMANDS},
    ),
}


def run(*command: str | Path, folder: Path, allowed: tuple[int, ...] = (0,)) -> str:
    result = subprocess.run(
        command, cwd=folder, capture_output=True, text=True, encoding="utf-8", check=False
    )
    if result.returncode not in allowed:
        sys.exit(f"{command} exited with {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout


def install(folder: Path, name: str, version: str, date: str, wheel: Path) -> Path:
    environment = folder / version
    run("uv", "venv", "--python", PYTHON, environment, folder=folder)
    python = environment / "bin" / "python"
    install = ["uv", "pip", "install", "--python", python]
    run(*install, "--exclude-newer", date, f"{name}=={version}", folder=folder)
    run(*install, "--no-deps", wheel, folder=folder)
    return python


def compare(name: str, wheel: Path) -> str:
    program = PROGRAMS[name]
    lines = [f"{name} {program.old} to {program.new}"]
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        for file, code in program.files.items():
            (folder / file).write_text(code, encoding="utf-8")
        old, new = (
            install(folder, name, version, program.date, wheel)
            for version in (program.old, program.new)
        )
        for target in program.targets:
            tool = ["-m", "cli_compat"]
            saved = run(old, *tool, "snapshot", target, folder=folder)
            lines += ["", saved.strip()]
            # The same version again has to give nothing.
            same = run(old, *tool, "check", folder=folder)
            if len(same.splitlines()) != 2:
                sys.exit(f"{target} is different from itself:\n{same}")
            lines.append(run(new, *tool, "check", folder=folder, allowed=(0, 1)).strip())
    return "\n".join(lines) + "\n"


def main(name: str, wheel: str) -> None:
    if "CI" not in os.environ:
        sys.exit("This runs other people's code. Set CI=1 if you really want that here.")
    found = compare(name, Path(wheel).resolve())
    print(found)
    file = EXPECTED / f"{name}.txt"
    expected = file.read_text(encoding="utf-8") if file.exists() else ""
    if found != expected:
        lines = difflib.unified_diff(
            expected.splitlines(), found.splitlines(), "expected", "found", lineterm=""
        )
        sys.exit("The findings have changed:\n" + "\n".join(lines))


if __name__ == "__main__":
    main(*sys.argv[1:])
