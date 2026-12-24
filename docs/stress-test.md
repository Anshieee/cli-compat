# Stress test

What was done to find out where cli-compat goes wrong, and what came out of it. Everything here can be
run again. The first three parts are in the test suite. The last one is the
[Real programs](../.github/workflows/real-programs.yml) workflow.

## 1. A planted change for every rule

Each rule has two versions of a small program with exactly that change between them, and the test
expects that rule and nothing unexpected with it.

| Framework | Rules planted | Not possible in this framework |
| --- | --- | --- |
| argparse | 38 of 38 | |
| Click | 35 of 38 | The 3 about shortened options, which only argparse allows |
| Typer | 33 of 38 | The same 3, and the 2 about options with a varying number of values |

**Result:** all are found.

## 2. Rules that should always hold

[Hypothesis](https://hypothesis.readthedocs.io) makes up programs, with up to two levels of commands.

- A program compared with itself, directly or through a saved file, gives no changes.
- Swapping old and new turns additions into removals. The same goes for the other pairs, such as
  "now required" and "now optional". Changes that break both ways, such as a changed default, are
  reported both ways.

**Result:** both hold. The longest run tried 30,000 pairs of programs for the second one. It found one
mistake, now fixed: a new option that took over a spelling from another option could be listed under that
spelling instead of its new one.

## 3. Does what worked still work?

This one doesn't trust the rules. It makes a real argparse or Click program and a slightly changed
version of it, and compares them. If nothing breaking is reported, it runs command lines on both. Whatever
the old version accepted has to be accepted by the new one, with the same values.

The longest runs tried 6,000 pairs for each framework, with the newest Click and with 8.1.0, the oldest one
supported. **It found breaking changes that were missed:**

| What was missed | Now |
| --- | --- |
| When one argument becomes optional, a value can go to a different argument | Fixed, with the new rule `arguments-shared-differently` |
| When a flag `-a` starts to take a value that can be left out, `-ab` no longer means `-a -b` | Fixed, part of `option-swallows-arguments` |
| When a flag starts to take a value and has a default, leaving it out gives something else | Fixed, part of `default-changed` |
| In Click 8.3 and later, a required option with `default=None` can be left out | Fixed |
| In Click, `--offset -5` stops working when the value becomes optional | Known limitation, in the README |
| In argparse, options written between the arguments can change what each argument gets | Known limitation, in the README |
| When an option starts to keep every value, a script that gives it twice gets both | Known limitation, in the README. It's reported as an addition |

The test leaves out command lines that run into those three limitations. It covers options and arguments,
but not commands, Typer, or options that were removed or moved. Those are only tested in part 1.

## 4. Five real programs

Two past releases of each, installed from PyPI in GitHub Actions with Python 3.11 on Linux. Every finding
was looked up by hand in the project's own changelog. The full output is in
[tests/real_programs/expected](../tests/real_programs/expected), and the workflow fails if it changes.

| Program | Releases | Breaking | Additions | Harmless |
| --- | --- | --- | --- | --- |
| black (Click) | 23.1.0 to 24.1.0 | 1 | 4 | 0 |
| flask (Click) | 2.1.3 to 2.3.0 | 1 | 5 | 0 |
| httpie (argparse) | 2.6.0 to 3.2.0 | 2 | 6 | 1 |
| mkdocs (Click) | 1.4.3 to 1.6.0 | 0 | 8 | 2 |
| twine (argparse) | 3.1.1 to 5.1.0 | 0 | 4 | 0 |

**Breaking changes**

- black: `--experimental-string-processing` was removed. The changelog says so.
- flask: `run --eager-loading/--lazy-loading` was removed. The changelog says so.
- httpie: `--cert-key` can't be shortened to `--cert-ke` any more, because of the new `--cert-key-pass`. This is
  true, but the changelog only mentions the new option.
- httpie: `--pretty` has a different default. **This is a false alarm.** The old version used an object of its own
  as the default, and the new one uses an enum. They mean the same, but cli-compat can't tell. It's a
  known limitation, in the README.

**Additions and harmless changes** are all real. The changelogs mention most of them. These they don't
mention as changes to the command line:

- black: `--target-version` accepts `py312`. The changelog only says that Python 3.12 syntax is supported.
- httpie: `--verbose` can be given twice. The changelog mentions it as `-vv`.
- mkdocs: `serve --livereload` is hidden from the help.
- twine: `--no-color` was added. The changelog only says that the output has colour.

**Changes in the changelogs that weren't found**

- httpie changed its default style on Windows. Only Linux was compared, so it didn't show.
- black can read the number of workers from an environment variable. Those aren't covered.

**Mistakes this found in cli-compat, now fixed**

- mkdocs: `serve --livereload` was reported as having a different default. It was on in both versions, but
  written in two ways.
- mkdocs: `--no-strict` was described as "a new way to write `--strict`", which is the opposite of what
  it does.

**Getting to the parsers.** Four of the five needed only a target on the command line. Twine's commands each build a
parser of their own inside a function that needs arguments, so those took a
[three-line file](../tests/real_programs/run.py). Twine's `--version` and `--no-color` were read from its `main()`.

## Not covered

- Real programs written with Typer.
- Real programs on macOS or Windows. The test suite itself runs on Linux and Windows, and has its own
  workflow for macOS.
- Programs that load commands from other installed packages. Flask can do this, but none were installed.
