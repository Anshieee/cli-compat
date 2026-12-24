# Changelog

Changes that users will notice. Version numbers follow [semantic versioning](https://semver.org). Before 1.0, a new minor
version may change the rules or the snapshot format. If it changes the format, you'll need to save a new snapshot.

## Unreleased

The first version, which will be 0.1.0.

- `cli-compat snapshot` saves what a program accepts as JSON, for argparse, Click and Typer.
- `cli-compat check` compares the program with that file. It sorts every change into breaking, addition or harmless, and
  suggests a major, minor or patch version. There are 38 rules.
- Breaking changes can be accepted in `pyproject.toml`, each with a reason.
- Output as text, as JSON, or as annotations in GitHub Actions.
