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
    theirs = example("github-actions.yml").replace("install . cli-compat", "install .")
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


def test_the_readme_output_is_real(tmp_path: Path) -> None:
    code = """
import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--quiet", action="store_true")
order = parser.add_subparsers().add_parser("order")
order.add_argument("--size")
"""
    package = tmp_path / "shop"
    package.mkdir()
    (package / "cli.py").write_text(code, encoding="utf-8")
    saved = run(tmp_path, "snapshot", "shop.cli:parser")
    assert f"$ cli-compat snapshot shop.cli:parser\n{saved.stdout}```" in README

    (package / "cli.py").write_text(code.replace("size", "amount"), encoding="utf-8")
    checked = run(tmp_path, "check")
    assert checked.returncode == 1
    assert f"$ cli-compat check\n{checked.stdout}```" in README

    # The two entries shown for pyproject.toml are accepted as they are.
    entries = "\n".join(re.findall(r"```toml\n(.*?)```", README, re.DOTALL))
    (tmp_path / "pyproject.toml").write_text(entries, encoding="utf-8")
    assert run(tmp_path, "check").returncode == 0
