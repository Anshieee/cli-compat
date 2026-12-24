"""The examples for people to copy, and the README."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml
from helpers import run

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def example(name: str) -> str:
    return (ROOT / "examples" / name).read_text(encoding="utf-8")


def test_the_readme_shows_the_examples_as_they_are() -> None:
    for name in ("github-actions.yml", "pre-commit-config.yaml"):
        assert f"```yaml\n{example(name)}```" in README


def test_this_project_runs_the_github_actions_example() -> None:
    def without_versions(text: str) -> Any:
        return yaml.safe_load(re.sub(r"(uses: \S+?)@.*", r"\1", text))

    ours = (ROOT / ".github/workflows/cli-compat.yml").read_text(encoding="utf-8")
    # The only difference: this project is cli-compat, so installing it once is enough.
    theirs = re.sub(r"(pip install \.) \S+", r"\1", example("github-actions.yml"))
    assert without_versions(ours) == without_versions(theirs)


def test_this_project_has_not_broken_its_own_command() -> None:
    result = run(ROOT, "check")
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_pre_commit_example(tmp_path: Path) -> None:
    # Find `cli-compat` where the tests are running, as in an activated environment.
    scripts = str(Path(sys.executable).parent)
    env = {
        **os.environ,
        "PATH": scripts + os.pathsep + os.environ["PATH"],
        "PRE_COMMIT_HOME": str(tmp_path / "cache"),
    }

    def call(*command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command, cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8", timeout=90
        )

    repo = tmp_path / "shop"
    repo.mkdir()
    code = 'import argparse\nparser = argparse.ArgumentParser()\nparser.add_argument("--size")\n'
    (repo / "shop.py").write_text(code, encoding="utf-8")
    (repo / ".pre-commit-config.yaml").write_text(
        example("pre-commit-config.yaml"), encoding="utf-8"
    )
    assert run(repo, "snapshot", "shop:parser").returncode == 0
    assert call("git", "init", "-q").returncode == 0
    assert call("git", "add", ".").returncode == 0
    pre_commit = (sys.executable, "-m", "pre_commit", "run", "--all-files")
    result = call(*pre_commit)
    assert result.returncode == 0, result.stdout + result.stderr

    (repo / "shop.py").write_text(code.replace("size", "amount"), encoding="utf-8")
    result = call(*pre_commit)
    assert result.returncode == 1
    assert "breaking: --size: was removed [option-removed]" in result.stdout


def blocks(language: str) -> list[str]:
    return re.findall(rf"```{language}\n(.*?)```", README, re.DOTALL)


def test_the_quick_start_word_for_word(tmp_path: Path) -> None:
    first, second = blocks("python")
    outputs = []
    for code, block in zip((first, second), blocks("console"), strict=True):
        (tmp_path / "shop.py").write_text(code, encoding="utf-8")
        command, expected = block.split("\n", 1)
        result = run(tmp_path, *command.removeprefix("$ cli-compat ").split())
        assert result.stdout == expected
        outputs.append(result)
    assert [each.returncode for each in outputs] == [0, 1]

    # What the README says about the new version is true.
    def shop(*args: str) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, "shop.py", *args]
        return subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)

    assert shop("tea", "--wrap").returncode == 2
    assert "size='medium'" in shop("tea").stdout

    (beginning,) = blocks("json")
    assert run(tmp_path, "check", "--format", "json").stdout.startswith(beginning.rstrip())

    # Of the two entries shown, the first covers --wrap and the second has nothing to do.
    (tmp_path / "pyproject.toml").write_text("\n".join(blocks("toml")), encoding="utf-8")
    result = run(tmp_path, "check")
    assert result.returncode == 1
    assert "accepted: --wrap: was removed (accepted: Renamed to --gift-wrap" in result.stdout
    assert "breaking: --size" in result.stdout
    assert "nothing matches the accepted change abbreviation-ambiguous" in result.stderr


def test_the_real_example_is_what_was_found() -> None:
    found = (ROOT / "tests/real_programs/expected/flask.txt").read_text(encoding="utf-8")
    (shown,) = blocks("text")
    assert found.endswith(shown)


def test_links_work_from_pypi_too() -> None:
    # PyPI shows the README on its own, so links to other files have to be complete.
    here = "https://github.com/opensourcedragon/cli-compat/blob/main/"
    links = re.findall(r"\]\((.*?)\)", README)
    assert links
    for link in links:
        assert link.startswith("https://")
        if link.startswith(here):
            assert (ROOT / link.removeprefix(here)).is_file(), link
