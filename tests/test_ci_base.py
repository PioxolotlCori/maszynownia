"""The base the CI steps `standard` and `masz` compare against: their real scripts from `.woodpecker.yaml`, run by
`sh` on small repositories, with `uv` and `uvx` replaced by stubs that record the `--base` of the check."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest
from conftest import commit, git, write_file

PIPELINE = Path(__file__).resolve().parent.parent / ".woodpecker.yaml"
STUB = """#!/bin/sh
check=
while [ $# -gt 0 ]; do
    [ "$1" = check ] && check=1
    if [ -n "$check" ] && [ "$1" = --base ]; then echo "$2" >"$BASE_FILE"; exit 0; fi
    [ "$1" = tools ] && echo '{}'
    shift
done
exit 0
"""


def block(lines: list[str], header: str, start: int = 0) -> str:
    """The YAML literal block that begins on the first line matching `header` at or after `start`."""
    first = next(i for i in range(start, len(lines)) if re.fullmatch(header, lines[i]))
    indent = len(lines[first]) - len(lines[first].lstrip())
    body: list[str] = []
    for line in lines[first + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    return textwrap.dedent("\n".join(body)) + "\n"


def step_script(step: str) -> str:
    """The commands of a pipeline step, joined into one script as Woodpecker does."""
    lines = PIPELINE.read_text(encoding="utf-8").splitlines()
    start = lines.index(f"  - name: {step}")
    first = lines.index("    commands:", start) + 1
    script = ""
    for number in range(first, len(lines)):
        if lines[number].startswith("  - name:"):
            break
        if shared := re.fullmatch(r"      - \*(\w+)", lines[number]):
            script += block(lines, rf"  - &{shared[1]} \|")
        elif lines[number] == "      - |":
            script += block(lines, r"      - \|", number)
    assert "check --base" in script
    return script


class Step:
    """One CI step, run in a repository the way the pipeline runs it."""

    def __init__(self, name: str, tmp: Path) -> None:
        self.script = tmp / "step.sh"
        self.script.write_text(step_script(name), encoding="utf-8", newline="\n")
        self.recorded = tmp / "base"
        stubs = tmp / "bin"
        stubs.mkdir()
        for tool in ("uv", "uvx"):
            (stubs / tool).write_text(STUB, encoding="utf-8", newline="\n")
            (stubs / tool).chmod(0o755)
        self.env = {**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}", "BASE_FILE": str(self.recorded)}

    def run(self, root: Path, event: str, prev: str = "", branch: str = "main") -> tuple[int, str, str | None]:
        """Exit code, output and the base given to the check (None: the check did not run)."""
        self.recorded.unlink(missing_ok=True)
        shell = shutil.which("sh")
        assert shell is not None
        env = self.env | {
            "CI_PIPELINE_EVENT": event,
            "CI_PREV_COMMIT_SHA": prev,
            "CI_COMMIT_BRANCH": branch,
            "CI_COMMIT_TARGET_BRANCH": "main",
            "STANDARD_REF": "0" * 40,
        }
        command = [shell, str(self.script)]
        done = subprocess.run(command, check=False, cwd=root, env=env, capture_output=True, text=True)
        base = self.recorded.read_text().strip() if self.recorded.exists() else None
        return done.returncode, done.stdout + done.stderr, base

    def base(self, root: Path, event: str, prev: str = "", branch: str = "main") -> str | None:
        code, out, base = self.run(root, event, prev, branch)
        assert code == 0, out
        return base


@pytest.fixture(params=["standard", "masz"])
def step(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Step:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.invalid")
    return Step(request.param, tmp_path)


def new_commit(root: Path, name: str) -> str:
    write_file(root, name)
    commit(root)
    return git(root, "rev-parse", "HEAD")


def new_repo(root: Path) -> str:
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    return new_commit(root, "a")


def test_merged_pr_is_compared_with_main_before_the_merge(step: Step, tmp_path: Path) -> None:
    """Defect: after a merge the base is the head of the merged PR, the diff is empty and a violation passes."""
    root = tmp_path / "repo"
    a = new_repo(root)
    git(root, "checkout", "-qb", "feature")
    new_commit(root, "b1")
    b2 = new_commit(root, "b2")
    git(root, "checkout", "-q", "main")
    git(root, "merge", "-q", "--no-ff", "-m", "merge feature", "feature")
    merge = git(root, "rev-parse", "HEAD")
    for prev in (b2, a, "", "0" * 40):
        assert step.base(root, "push", prev) == a, prev
    assert step.base(root, "manual", merge) == a
    assert step.base(root, "cron", merge) == a
    new_commit(root, "n")
    assert step.base(root, "push", b2) == merge
    assert step.base(root, "push", a) == a


def test_commits_without_a_merge(step: Step, tmp_path: Path) -> None:
    """Defect: several commits pushed at once are compared only with the last one, or a first commit is not checked."""
    root = tmp_path / "repo"
    a = new_repo(root)
    assert step.base(root, "push") == a
    c = new_commit(root, "c")
    d = new_commit(root, "d")
    code, out, base = step.run(root, "push", a)
    assert (code, base) == (0, a) and "base widened" in out, out
    code, out, base = step.run(root, "push", "0" * 40)
    assert (code, base) == (0, c) and "only the last commit is compared" in out, out
    assert step.base(root, "push") == c
    assert step.base(root, "manual", d) == c
    git(root, "commit", "-q", "--allow-empty", "-m", "e", "-m", f"parent {a}")
    assert step.base(root, "push") == d
    other = tmp_path / "message"
    other.mkdir()
    git(other, "init", "-q", "-b", "main")
    write_file(other, "a")
    git(other, "add", "-A")
    git(other, "commit", "-qm", "first", "-m", f"parent {a}")
    assert step.base(other, "push") == git(other, "rev-parse", "HEAD")


def test_branches_are_compared_with_main(step: Step, tmp_path: Path) -> None:
    """Defect: a PR or a manual run on a branch sees only the last commit of the branch."""
    origin = tmp_path / "origin"
    a = new_repo(origin)
    fork = new_commit(origin, "c")
    root = tmp_path / "repo"
    git(tmp_path, "clone", "-q", origin.as_uri(), str(root))
    git(root, "checkout", "-qb", "feature")
    new_commit(root, "p1")
    new_commit(root, "p2")
    assert step.base(root, "pull_request", branch="main") == fork
    assert step.base(root, "manual", branch="feature") == fork
    git(root, "checkout", "-q", "main")
    assert step.base(root, "manual", branch="old-main") == a


def test_branch_without_a_common_base_with_main_is_red(step: Step, tmp_path: Path) -> None:
    """Defect: a manual run on a branch that cannot be compared with main checks its last commit only and is green."""
    root = tmp_path / "repo"
    new_repo(root)
    git(root, "checkout", "-qb", "feature")
    new_commit(root, "p1")
    new_commit(root, "p2")
    code, out, base = step.run(root, "manual", branch="feature")
    assert code != 0 and base is None and "no common base with main" in out, out


def test_shallow_clone_without_the_parent_is_red(step: Step, tmp_path: Path) -> None:
    """Defect: a clone without the parent compares the tree with itself and the pipeline stays green."""
    origin = tmp_path / "origin"
    new_repo(origin)
    c = new_commit(origin, "c")
    new_commit(origin, "d")
    shallow = tmp_path / "shallow1"
    git(tmp_path, "clone", "-q", "--depth", "1", origin.as_uri(), str(shallow))
    for event in ("push", "manual"):
        code, out, base = step.run(shallow, event, c)
        assert code != 0 and base is None and "not in the clone" in out, out
    deeper = tmp_path / "shallow2"
    git(tmp_path, "clone", "-q", "--depth", "2", origin.as_uri(), str(deeper))
    assert step.base(deeper, "push") == c
