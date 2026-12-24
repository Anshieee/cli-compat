# cli-compat

Find changes to a Python command line program that would break its users' scripts.

**In early development. It isn't on PyPI, and it isn't ready to rely on yet.**

If you remove an option or rename a command, every script that uses it stops working. cli-compat saves
a description of what your program accepts, then compares later versions with it.

## What works now

Only argparse programs, and only these changes: removed and added options, new required options, and
removed and added commands. **Other changes aren't reported yet**, so "No changes found" doesn't mean
a release is safe.

```console
$ cli-compat snapshot shop.cli:parser
Saved shop.cli:parser to cli-compat.json
$ cli-compat check
breaking: order: --size was removed [option-removed]
```

If a function builds your parser, add brackets so that it gets called: `shop.cli:build_parser()`.

cli-compat imports your program, so any code at the top level of its modules runs. It doesn't run your
program's commands. The one thing it calls is a function you name with brackets, so choose one that
only builds the parser, not your `main()`.

Exit codes: 0 means nothing breaking was found, 1 means there are breaking changes, and 2 means the
check couldn't be done.

## Planned

- Click and Typer programs
- Defaults, choices, numbers of values, the order of arguments, and argparse abbreviations
- Accepting a breaking change on purpose
- Suggesting a major, minor or patch version bump
- Examples for GitHub Actions and pre-commit

## Similar tools

- [cliguard](https://github.com/Bryandero98/cliguard) runs on Node.js and covers several JavaScript
  frameworks and Cobra, as well as Click for Python.
- [usage diff](https://usage.jdx.dev/cli/diff) compares programs in any language that can describe
  themselves as a "usage spec".

## License

MIT
