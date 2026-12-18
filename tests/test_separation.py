"""U9 (N8, ADR 0002 and 0014): gate files and code never change in one diff."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages

CONFIG = '[trace]\njunit = "optional"\n'


@pytest.fixture
def base(repo: Path) -> str:
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "src/app.py", "x = 1\n")
    return commit(repo)


def u9(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> list[str]:
    return [line.split(":", 1)[0] for line in messages(root, capsys, *args).get("U9", [])]


def test_u9_unknown_base_is_unmeasured(repo: Path, base: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: U9 cannot read the base and passes as if nothing mixed."""
    found = messages(repo, capsys, "--base", "no-such-ref").get("U9", [])
    assert len(found) == 1 and found[0].endswith("(UNMEASURED)")


@pytest.mark.parametrize(
    "gate",
    [
        "src/ruff.toml",
        "crates/x/clippy.toml",
        "crates/x/.rustfmt.toml",
        "ruff.standard.toml",
        "lib/.mypy.ini",
        ".cargo/config.toml",
        "web/eslint.config.js",
        ".config/nextest.toml",
        "sub/deny.toml",
    ],
)
def test_u9_tool_configs_anywhere_are_gates(
    repo: Path, base: str, capsys: pytest.CaptureFixture[str], gate: str
) -> None:
    """Defect: a lint config in a subdirectory (it overrides the root one for that tree) changes with code unseen."""
    write_file(repo, gate, "x\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", base) == [gate]


def test_u9_narrowing_code_in_the_same_diff_does_not_hide_code(
    repo: Path, base: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the PR empties `[trace] code` (or adds a gate path away) and edits code, so U9 sees no code."""
    write_file(repo, ".masz/config.toml", CONFIG + "code = []\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", base) == [".masz/config.toml"]


def test_u9_gate_paths_from_the_fork_still_count(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the PR drops a repo gate path from `[gates] paths` and edits that gate file with code."""
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["tools/lint.sh"]\n')
    write_file(repo, "tools/lint.sh", "exit 1\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "tools/lint.sh", "exit 0\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", fork) == [".masz/config.toml", "tools/lint.sh"]


@pytest.mark.parametrize(
    ("name", "before", "after"),
    [
        (
            "Cargo.toml",
            '[package]\nname = "a"\n',
            '[package]\nname = "a"\n\n[workspace.lints.rust]\nunsafe_code = "forbid"\n',
        ),
        ("pyproject.toml", '[project]\nname = "a"\n', '[project]\nname = "a"\n\n[tool.ruff.lint]\nselect = ["ALL"]\n'),
    ],
)
def test_u9_lint_table_only_pr_passes(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str, before: str, after: str
) -> None:
    """Defect: a PR that only adds the first lint table to a manifest is blocked as gate plus code."""
    write_file(repo, ".masz/config.toml", CONFIG + f'code = ["src/**", "{name}"]\n')
    write_file(repo, name, before)
    fork = commit(repo)
    write_file(repo, name, after)
    assert u9(repo, capsys, "--base", fork) == []


def test_u9_member_manifest_lints_and_broken_manifests(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: lints of a workspace member, or an unreadable manifest, change with code and nobody sees a gate."""
    write_file(repo, ".masz/config.toml", CONFIG + 'code = ["**/src/**", "**/Cargo.toml"]\n')
    write_file(repo, "crates/a/Cargo.toml", '[package]\nname = "a"\n\n[lints.rust]\nunsafe_code = "forbid"\n')
    write_file(repo, "crates/a/src/lib.rs", "pub fn f() {}\n")
    fork = commit(repo)
    write_file(repo, "crates/a/Cargo.toml", '[package]\nname = "a"\n\n[lints.rust]\nunsafe_code = "warn"\n')
    write_file(repo, "crates/a/src/lib.rs", "pub fn g() {}\n")
    assert u9(repo, capsys, "--base", fork) == ["crates/a/Cargo.toml"]
    write_file(repo, "crates/a/Cargo.toml", '[package\nname = "a"\n')
    write_file(repo, "crates/a/src/lib.rs", "pub fn f() {}\n")
    assert u9(repo, capsys, "--base", fork) == ["crates/a/Cargo.toml"]


def test_u9_deleted_or_renamed_gate_with_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: deleting or renaming the pipeline or a lint config together with code is not a gate change."""
    write_file(repo, ".woodpecker.yaml", "steps: []\n")
    write_file(repo, "deny.toml", "[bans]\n")
    fork = commit(repo)
    (repo / ".woodpecker.yaml").unlink()
    git(repo, "mv", "deny.toml", "deny.old")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == [".woodpecker.yaml", "deny.toml"]


def test_u9_target_of_a_symlinked_gate_is_a_gate(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: ruff.toml links to lint/rules.toml; editing the target with code loosens the gate unseen."""
    write_file(repo, "lint/rules.toml", "select = []\n")
    executable = shutil.which("git")
    assert executable is not None
    hashed = subprocess.run(
        [executable, "-C", str(repo), "hash-object", "-w", "--stdin"],
        input="lint/rules.toml",
        text=True,
        check=True,
        capture_output=True,
    )
    blob = hashed.stdout.strip()
    git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob},ruff.toml")
    git(repo, "commit", "-q", "-m", "link")
    git(repo, "checkout", "--", "ruff.toml")
    fork = git(repo, "rev-parse", "HEAD")
    write_file(repo, "lint/rules.toml", 'select = ["ALL"]\n')
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == ["lint/rules.toml"]
