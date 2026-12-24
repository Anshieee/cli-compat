# Contributing

Thank you for helping. The most useful thing you can send is a real change to a program that cli-compat got wrong: one
that broke somebody's script and wasn't reported, or one that was reported and is harmless. A bug report without a fix is
welcome too.

Issues labelled
[good first issue](https://github.com/opensourcedragon/cli-compat/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
are small jobs that don't need you to know the code already. Leave a comment to say that you're working on one. For a new
rule or a new option, open an issue first, so that you don't spend time on something that won't fit.

## Set up

You need Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv downloads Python if you don't have a
suitable version.

```console
git clone https://github.com/opensourcedragon/cli-compat
cd cli-compat
uv sync
uv run pytest
```

The tests take about half a minute. To send a change, fork the repository on GitHub first, and clone your fork instead.

## How it works

1. `_load.py` imports the program that the user named.
2. `_argparse.py` or `_click.py` turns it into a `Command`, which holds `Option` and `Argument` objects. These don't depend
   on the framework, and they are what the snapshot saves. `_click.py` also reads Typer.
3. `_compare.py` compares two of those and gives a list of `Change` objects, each with the name of a rule.
4. `_accept.py` reads the accepted changes from `pyproject.toml`, and `_cli.py` prints the result.

| File | What it does |
| --- | --- |
| `src/cli_compat/_model.py` | `Command`, `Option`, `Argument` and the snapshot format |
| `src/cli_compat/_rules.py` | Every rule, with its level, meaning and example |
| `tests/test_rules.py` | Runs the example of each rule, and many small cases |
| `tests/test_planted_changes.py` | One change per rule in Click and in Typer |
| `tests/test_properties.py` | Made-up programs, compared and run |
| `tests/test_known_limits.py` | Shows that the limitations in the README are still true |
| `tests/test_examples.py` | Runs the README and the examples |
| `tests/real_programs/` | Compares past releases of five real programs, in GitHub Actions only |

## Fix a wrong result

Start with a test. `tests/test_rules.py` has a list of cases, each with the lines before, the lines after and the rules
to expect. Most fixes are then a few lines in `_compare.py` or in one of the two readers.

If something is hard to decide, ask: could a command line that worked before now fail, or do something else? If so, it's
breaking.

## Add a rule

1. Add it to `RULES` in `_rules.py`, with a level, a sentence or two about what it means, and a small argparse example
   from before and after the change. The example is run as a test.
2. Report it in `_compare.py`. If it needs something that the snapshot doesn't hold yet, add that to `_model.py` and to
   both readers. Give it a default, so that older snapshots can still be read.
3. Plant the change in Click and in Typer in `tests/test_planted_changes.py`. If a framework can't have it, add the rule
   to the list at the top of that file.
4. In `tests/test_properties.py`, say what the change becomes when old and new are swapped.
5. Run `uv run python tests/rules_page.py` to make `docs/rules.md` again.

## Check your change

```console
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest
```

cli-compat checks its own command on every pull request. If you add an option to it, that shows up as an addition, which
is fine. The maintainer saves a new `cli-compat.json` after a release.

If users will notice the difference, change the README too. You don't need to touch `CHANGELOG.md`, which the maintainer
updates before a release.

## What fits

- Python programs that use argparse, Click or Typer. Other languages and reading `--help` text are out of scope.
- It must never run a program's commands.
- It has no dependencies, and should stay that way.
