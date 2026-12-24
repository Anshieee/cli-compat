# cli-compat

Find changes to a Python command line program that would break its users' scripts. Works with
argparse, Click and Typer.

**In early development. It isn't on PyPI yet.** It has been tried on past releases of black, flask, httpie,
mkdocs and twine. See [what it got right and wrong](docs/stress-test.md).

If you remove an option, rename a command or change a default, scripts that use your program can stop
working, or quietly do something else. cli-compat saves a description of what your program accepts,
then compares later versions with it.

## How it works

Save a snapshot, and commit it with your code:

```console
$ cli-compat snapshot shop.cli:parser
Saved shop.cli:parser to cli-compat.json (commands: 1, options: 4)
```

Check it whenever the program changes:

```console
$ cli-compat check
breaking: order --size: was removed [option-removed]
addition: order --amount: was added [option-added]
Suggested version bump: major
```

Every change is one of three kinds. [docs/rules.md](docs/rules.md) lists them all, with examples.

- **breaking**: scripts can stop working or do something else. Suggests a major version.
- **addition**: everything that worked still works. Suggests a minor version.
- **harmless**: scripts won't notice. Suggests a patch version.

Exit codes: 0 means there are no breaking changes, or you accepted them all. 1 means there are
breaking changes. 2 means the check couldn't be done.

After a release, save a new snapshot to compare the next one with.

## Which program to name

| Your program | What to write |
| --- | --- |
| A Click command or group, or a Typer app | `shop.cli:app` |
| An argparse parser | `shop.cli:parser` |
| A function that returns an argparse parser | `shop.cli:build_parser()` |
| A `main()` that builds an argparse parser and uses it | `shop.cli:main()` |

**It imports your program but never runs its commands.** Importing runs any code at the top level of
your modules. A function is only called if you add the brackets, and it is stopped as soon as it asks
argparse to read the arguments. Anything it does before that does happen, so check that your `main()`
does nothing important first. If your `main()` uses more than one parser, the first one is read.

## Accepting a breaking change

Give a reason in `pyproject.toml`. The check then passes, but still suggests a major version.

```toml
[[tool.cli-compat.accept]]
rule = "option-removed"
where = "order --size"
reason = "Replaced by --amount in 3.0"
```

Leave out `where` to accept a rule for the whole program. That suits `abbreviation-ambiguous`: argparse
lets people shorten `--verbose` to `--verb`, so nearly any new option can break someone. If you never
promised that, say so once:

```toml
[[tool.cli-compat.accept]]
rule = "abbreviation-ambiguous"
reason = "Shortened options aren't supported"
```

## GitHub Actions

Breaking changes show up as annotations on the pull request. This needs cli-compat to be on PyPI, so it
won't work yet.

```yaml
# Save this as .github/workflows/cli-compat.yml
name: CLI compatibility

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  cli-compat:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.14"
      - run: pip install . cli-compat
      - run: cli-compat check --format github
```

## pre-commit

```yaml
# Save this as .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: cli-compat
        name: Check the command line for breaking changes
        entry: cli-compat check
        # Your program has to be importable, so this uses the environment you commit from.
        language: system
        files: \.py$
        pass_filenames: false
```

## Other tools

`cli-compat check --format json` prints the result as JSON.

## What it doesn't cover

- Programs that aren't written in Python, or that use another framework.
- What the program does and prints. Only what it accepts is compared.
- The type of a value, such as text becoming a whole number, and limits such as a smallest number.
- Options that can't be used together, and environment variables that set an option.
- A default that is worked out when the program starts, such as the number of processors, can differ
  between your computer and CI. Folders inside your home folder or the current folder are handled.
  For others, accept `default-changed` for that option.
- If either version works out a default when it runs, or uses an object of its own to stand for one,
  the two can't be compared. A change is then reported as breaking, even if it makes no difference.
- In Click, an option whose value becomes optional no longer accepts a value that starts with a dash,
  such as `--offset -5`. This is reported as an addition.
- An option that starts to keep every value is an addition. A script that gives it twice, and counted on
  the last one winning, does change.
- If an argparse argument becomes optional, people who write options between the arguments, as in
  `copy a.txt --force b.txt`, can get an error or different values. This is reported as an addition.
- An argparse argument that starts to take everything after it, options included
  (`argparse.REMAINDER`), is treated like one that takes any number of values.
- A renamed command, or an option whose name also changed inside the program, is reported as one
  removed and one added.

## Similar tools

- [cliguard](https://github.com/Bryandero98/cliguard) runs on Node.js and covers several JavaScript
  frameworks and Cobra, as well as Click for Python.
- [usage diff](https://usage.jdx.dev/cli/diff) compares programs in any language that can describe
  themselves as a "usage spec".

## License

MIT
