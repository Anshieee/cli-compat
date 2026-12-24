"""Programs written with Click and Typer, with the versions that are installed."""

from __future__ import annotations

import enum
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

import click
import pytest
import typer
from helpers import run

from cli_compat._click import read_click, read_typer
from cli_compat._compare import compare
from cli_compat._model import Command, Snapshot


def found(before: Command, after: Command) -> list[tuple[str, str]]:
    return [(each.rule, each.where) for each in compare(before, after)]


def click_program(*parameters: Callable[[Any], Any], **settings: Any) -> Command:
    def shop(**values: Any) -> None:
        raise AssertionError("the command was run")

    function: Any = shop
    for parameter in reversed(parameters):
        function = parameter(function)
    return read_click(click.command(**settings)(function))


class Size(enum.Enum):
    small = "s"
    large = "l"


o, a = click.option, click.argument
NONE_IS_A_DEFAULT = hasattr(click.core, "UNSET")


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ([o("--a")], [], [("option-removed", "--a")]),
        ([o("--a")], [o("--b", "a")], [("option-renamed", "--a")]),
        ([o("-v", "--verbose")], [o("--verbose")], [("option-spelling-removed", "-v")]),
        ([o("--a/--no-a")], [o("--a", is_flag=True)], [("option-spelling-removed", "--no-a")]),
        ([o("--a")], [o("--a", required=True)], [("option-now-required", "--a")]),
        # Nobody can answer a prompt in a script, unless the option may be left out.
        ([o("--a")], [o("--a", prompt=True)], [("option-now-required", "--a")]),
        ([], [o("--a", prompt=True)], [("required-option-added", "--a")]),
        # A default is enough for something that is required.
        ([o("--a", default="x")], [o("--a", default="x", required=True)], []),
        ([o("--a")], [o("--a", nargs=2)], [("option-needs-more-values", "--a")]),
        ([o("--a")], [o("--a", is_flag=True)], [("option-takes-fewer-values", "--a")]),
        (
            [o("--a", is_flag=True), a("x")],
            [o("--a", is_flag=False, flag_value="y"), a("x")],
            [("option-swallows-arguments", "--a")],
        ),
        ([o("--a", multiple=True)], [o("--a")], [("option-not-repeatable", "--a")]),
        ([o("-v", count=True)], [o("-v", is_flag=True)], [("option-not-repeatable", "-v")]),
        ([o("--a", default=1)], [o("--a", default=2)], [("default-changed", "--a")]),
        (
            [o("--on", "how", flag_value="on", default=True), o("--off", "how", flag_value="off")],
            [o("--on", "how", flag_value="on"), o("--off", "how", flag_value="off")],
            [("default-changed", "--on")],
        ),
        # These are on by default in both versions, as with --livereload in MkDocs.
        (
            [o("--a", flag_value="on", default=True)],
            [o("--a/--no-a", default=True)],
            [("option-spelling-added", "--no-a")],
        ),
        ([o("--a", flag_value="on", default="on")], [o("--a", flag_value="on", default=True)], []),
        # In Click 8.3 and later, a default of None is enough for something that is required.
        (
            [o("--a", required=True, default=None)],
            [o("--a", required=True)],
            [("option-now-required", "--a")] if NONE_IS_A_DEFAULT else [],
        ),
        (
            [o("--a", type=click.Choice(["x", "y"]))],
            [o("--a", type=click.Choice(["y", "z"]))],
            [("choice-removed", "--a"), ("choice-added", "--a")],
        ),
        ([o("--a")], [o("--a", hidden=True)], [("visibility-changed", "--a")]),
        ([a("x"), a("y")], [a("y"), a("x")], [("arguments-reordered", "(program)")]),
        ([a("x", required=False)], [a("x")], [("argument-now-required", "<x>")]),
        ([a("x", nargs=-1)], [a("x", nargs=-1, required=True)], [("argument-now-required", "<x>")]),
        # Click fills <y> from the end, so the last file would go there.
        (
            [a("x", nargs=-1)],
            [a("x", nargs=-1), a("y", required=False)],
            [("argument-inserted", "<y>")],
        ),
        # Click doesn't let people shorten options.
        ([o("--verbose")], [o("--verbose"), o("--version")], [("option-added", "--version")]),
    ],
)
def test_changes_in_click(
    before: list[Any], after: list[Any], expected: list[tuple[str, str]]
) -> None:
    assert found(click_program(*before), click_program(*after)) == expected


def test_click_details() -> None:
    program = click_program(
        o("--size", type=click.Choice(["s", "m"]), default="m"),
        o("--pair", type=(int, str), multiple=True),
        o("--later", default=lambda: 3),
        context_settings={"help_option_names": ["-h", "--help"]},
    )
    size, pair, later, help_option = program.options
    assert (size.choices, size.default) == (["s", "m"], "m")
    assert (pair.min_values, pair.max_values, pair.repeatable) == (2, 2, True)
    assert later.default == {"type": "builtins.function"}
    assert (help_option.name, help_option.spellings) == ("help", ["-h", "--help"])


def test_click_groups() -> None:
    @click.group(context_settings={"help_option_names": ["-h"]})
    def shop() -> None:
        raise AssertionError("the command was run")

    @shop.command(hidden=True)
    def order() -> None:
        raise AssertionError("the command was run")

    shop.add_command(order, "buy")
    program = read_click(shop)
    assert program.needs_command
    # Both names lead to the same command. Its settings come from the group.
    [(name, command)] = program.commands.items()
    assert {name, *command.aliases} == {"order", "buy"}
    assert command.hidden
    assert command.options[-1].spellings == ["-h"]


def typer_program(*functions: Callable[..., None]) -> Command:
    app = typer.Typer(add_completion=False)
    for function in functions:
        app.command(function.__name__.rstrip("_"))(function)
    return read_typer(app)


def test_typer_details() -> None:
    def order(
        item: str,
        note: Annotated[str | None, typer.Argument()] = None,
        size: Size = Size.small,
        sizes: Annotated[list[Size] | None, typer.Option()] = None,
        gift: bool = False,
        verbose: Annotated[int, typer.Option("--verbose", "-v", count=True)] = 0,
    ) -> None:
        raise AssertionError("the command was run")

    program = typer_program(order)
    item, note = program.arguments
    assert (item.name, item.min_values, note.name, note.min_values) == ("item", 1, "note", 0)
    options = {option.name: option for option in program.options}
    assert list(options) == ["size", "sizes", "gift", "verbose", "help"]
    # People type the value of the enum in Typer.
    assert (options["size"].choices, options["size"].default) == (["s", "l"], "s")
    assert (options["sizes"].choices, options["sizes"].repeatable) == (["s", "l"], True)
    assert (options["gift"].spellings, options["gift"].max_values) == (["--gift", "--no-gift"], 0)
    assert (options["verbose"].max_values, options["verbose"].repeatable) == (0, True)
    assert Snapshot.from_json(Snapshot("x:y", "typer", program).to_json()).program == program


def test_changes_in_typer() -> None:
    def order(item: str, size: Size = Size.small, count: int = 1) -> None: ...

    def order_(
        item: str,
        shop: str,
        size: Annotated[str, typer.Option()] = "s",
        amount: int = 1,
        name: Annotated[str, typer.Option()] = ...,  # type: ignore[assignment]
    ) -> None: ...

    def refund() -> None: ...

    assert found(typer_program(order, refund), typer_program(order_, refund)) == [
        ("choice-added", "order --size"),
        ("option-removed", "order --count"),
        ("option-added", "order --amount"),
        ("required-option-added", "order --name"),
        ("required-argument-added", "order <shop>"),
    ]
    # Typer drops the name of the command when there is only one, so scripts have to change.
    changes = found(typer_program(order), typer_program(order, refund))
    assert ("command-now-required", "(program)") in changes
    assert ("argument-removed", "<item>") in changes


@pytest.mark.parametrize(
    ("framework", "code"),
    [
        (
            "click",
            "import click\n@click.command()\n@click.option('--size')\n"
            "def program(size):\n    open('ran.txt', 'w')\n",
        ),
        (
            "typer",
            "import typer\nprogram = typer.Typer()\n@program.command()\n"
            "def order(size: str = ''):\n    open('ran.txt', 'w')\n",
        ),
    ],
)
def test_the_command_reads_click_and_typer(tmp_path: Path, framework: str, code: str) -> None:
    shop = tmp_path / "shop.py"
    shop.write_text(code, encoding="utf-8")
    assert run(tmp_path, "snapshot", "shop:program").returncode == 0
    assert f'"framework": "{framework}"' in (tmp_path / "cli-compat.json").read_text("utf-8")
    assert run(tmp_path, "check").returncode == 0

    shop.write_text(code.replace("size", "amount"), encoding="utf-8")
    result = run(tmp_path, "check")
    assert result.returncode == 1
    assert "breaking: --size: was removed [option-removed]" in result.stdout

    # Calling one of these would run it.
    result = run(tmp_path, "check", "shop:program()")
    assert result.returncode == 2
    assert "shop:program is the program itself. Leave out the '()'." in result.stderr
    assert not (tmp_path / "ran.txt").exists()


def test_a_typer_app_without_commands_is_explained(tmp_path: Path) -> None:
    (tmp_path / "shop.py").write_text("import typer\napp = typer.Typer()\n", encoding="utf-8")
    result = run(tmp_path, "snapshot", "shop:app")
    assert result.returncode == 2
    assert "Couldn't read shop:app: RuntimeError" in result.stderr
    assert "Traceback" not in result.stderr
