"""U9: a manifest that does not parse at the fork and at the base can be repaired, but only with the lint tables it
had before it broke; everything else about it stays as it was."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages, run

from maszynownia.common import open_repo
from maszynownia.trace.separation import _manifest_change

CONFIG = '[trace]\njunit = "optional"\ncode = ["**/src/**", "**/Cargo.toml", "**/pyproject.toml"]\n'
LINTS = '\n[workspace.lints.rust]\nunsafe_code = "forbid"\n'
GOOD = '[workspace]\nmembers = ["crates/*"]\n\n[workspace.dependencies]\nserde = "1"\n' + LINTS
# what two merged PRs left: the same key twice (not valid TOML)
BROKEN = GOOD.replace('serde = "1"\n', 'serde = "1"\nserde = "1"\n')
MEMBER = '[package]\nname = "a"\nversion = "0.1.0"\n'
PYPROJECT_GOOD = '[project]\nname = "x"\n\n[tool.ruff]\nline-length = 120\n'
PYPROJECT_BROKEN = PYPROJECT_GOOD.replace('name = "x"\n', 'name = "x"\nname = "x"\n')


def build(repo: Path, good: str = GOOD, broken: str = BROKEN, name: str = "Cargo.toml") -> tuple[str, str]:
    """A readable manifest, then the commit that breaks it: returns (readable commit, broken commit)."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, name, good)
    write_file(repo, "crates/a/Cargo.toml", MEMBER)
    write_file(repo, "crates/a/src/lib.rs", "pub fn a() {}\n")
    write_file(repo, "README.md", "# x\n")
    before = commit(repo)
    write_file(repo, name, broken)
    return before, commit(repo)


@pytest.fixture
def broken(repo: Path) -> str:
    return build(repo)[1]


def u9(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    return [line.split(":", 1)[0] for line in messages(root, capsys, "--base", base).get("U9", [])]


def u9_message(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> str:
    return " ".join(messages(root, capsys, "--base", base).get("U9", []))


def notes(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    _, out = run(root, capsys, "check", "--json", "--base", base)
    rules = json.loads(out)["rules"]
    return [note for rule in rules if rule["code"] == "U9" for note in rule["notes"]]


def test_the_incident_repair_passes_and_is_marked_as_a_repair(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest broken on the default branch (a key repeated by a merge) cannot be repaired by any PR, and a
    repair that passes is not visible to the reviewer."""
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, broken) == []
    found = notes(repo, capsys, broken)
    assert len(found) == 1 and "Cargo.toml" in found[0] and "Z3" in found[0]


def test_repair_with_the_lints_of_the_parent_and_a_changed_dependency_passes(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a repair may touch more than the break; the rest of a repaired manifest is an ordinary change."""
    write_file(repo, "Cargo.toml", GOOD.replace('serde = "1"', 'serde = "2"'))
    assert u9(repo, capsys, broken) == []


def test_repair_together_with_code_or_a_readme_passes_as_an_ordinary_change(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a repair with other files in the PR is refused although no lint changed."""
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "README.md", "# changed\n")
    assert u9(repo, capsys, broken) == []
    write_file(repo, "crates/a/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, broken) == []


def test_repair_with_other_lints_than_the_parent_is_refused_and_says_what_to_do(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the repair is a way to loosen a lint that nobody can compare with anything."""
    write_file(repo, "Cargo.toml", GOOD.replace('"forbid"', '"allow"'))
    assert u9(repo, capsys, broken) == ["Cargo.toml"]
    assert "last readable version" in u9_message(repo, capsys, broken)
    assert notes(repo, capsys, broken) == []


def test_repair_that_drops_or_adds_a_lint_table_is_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a whole lint table disappears (or a new one appears) in the repair."""
    write_file(repo, "Cargo.toml", GOOD.replace(LINTS, ""))
    assert u9(repo, capsys, broken) == ["Cargo.toml"]
    write_file(repo, "Cargo.toml", GOOD + '\n[workspace.lints.clippy]\nunwrap_used = "allow"\n')
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_repair_of_a_pyproject_follows_the_same_rule(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the repair is checked only for `Cargo.toml`; `[tool.ruff]` and `[tool.mypy]` are lints too."""
    _, base = build(repo, PYPROJECT_GOOD, PYPROJECT_BROKEN, "pyproject.toml")
    write_file(repo, "pyproject.toml", PYPROJECT_GOOD)
    assert u9(repo, capsys, base) == []
    write_file(repo, "pyproject.toml", PYPROJECT_GOOD.replace("120", "500"))
    assert u9(repo, capsys, base) == ["pyproject.toml"]


def test_a_manifest_that_is_still_unreadable_after_the_change_is_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: any change of an unreadable manifest passes, also one that leaves it unreadable."""
    write_file(repo, "Cargo.toml", BROKEN + "\n[\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_no_readable_ancestor_in_reach_is_refused(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a manifest that never parsed (no version to take the lints from) is repaired with any lints."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "Cargo.toml", BROKEN)
    write_file(repo, "crates/a/src/lib.rs", "pub fn a() {}\n")
    base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_break_further_back_than_the_limit_is_not_searched(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the search of the history has no limit and costs a run through all of it."""
    before, base = build(repo)
    assert before
    for number in range(52):
        write_file(repo, "Cargo.toml", BROKEN + f"# {number}\n")
        base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_the_manifest_missing_at_the_fork_is_not_a_repair(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the fork has no manifest and the base a broken one; the branch brings a new one with its own lints."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "crates/a/src/lib.rs", "pub fn a() {}\n")
    fork = commit(repo)
    git(repo, "checkout", "-q", "-b", "main2")
    write_file(repo, "Cargo.toml", BROKEN)
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "branch", fork)
    write_file(repo, "Cargo.toml", GOOD.replace('"forbid"', '"allow"'))
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_the_manifest_removed_at_the_base_is_not_a_repair(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the fork has the broken manifest, the base removed it, and the branch brings one back as a 'repair'."""
    _, fork = build(repo)
    git(repo, "checkout", "-q", "-b", "main2")
    (repo / "Cargo.toml").unlink()
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "branch", fork)
    write_file(repo, "Cargo.toml", GOOD.replace('"forbid"', '"allow"'))
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_manifest_readable_at_the_fork_is_judged_as_before(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base broke the manifest after the branch forked; the branch loosens a lint and passes as a repair."""
    good, broken_commit = build(repo)
    git(repo, "checkout", "-q", "-b", "branch", good)
    write_file(repo, "Cargo.toml", GOOD.replace('"forbid"', '"allow"'))
    write_file(repo, "crates/a/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, broken_commit) == ["Cargo.toml"]


def test_a_manifest_that_is_not_utf8_is_not_a_repair(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: bytes outside UTF-8 in the new version hide what the manifest says."""
    (repo / "Cargo.toml").write_bytes(GOOD.encode() + b"# \xff\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_a_manifest_that_is_not_utf8_at_the_base_is_not_a_repair(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a base that is both invalid TOML and invalid UTF-8 counts as a plain unreadable manifest."""
    build(repo)
    (repo / "Cargo.toml").write_bytes(b'serde = "\xff"\nserde = 1\n')
    base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_deleted_manifest_or_one_replaced_by_a_directory_is_not_a_repair(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: removing the broken manifest (or turning it into a directory) passes as a repair."""
    (repo / "Cargo.toml").unlink()
    write_file(repo, "crates/a/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]
    write_file(repo, "Cargo.toml/inner.txt", "x\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_a_symlinked_manifest_is_not_a_repair(repo: Path, broken: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Defect: a symlink in place of the manifest hides what the file says. The checkout may not create symlinks, so the
    file system answer is simulated for that one path."""
    write_file(repo, "Cargo.toml", GOOD)
    opened = open_repo(repo)
    real = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == repo / "Cargo.toml" or real(self))
    assert _manifest_change(opened, (broken,), "Cargo.toml", moved=False) == (True, True)
    monkeypatch.setattr(Path, "is_symlink", real)
    assert _manifest_change(opened, (broken,), "Cargo.toml", moved=False) == (False, True)


def test_a_nested_manifest_behind_a_directory_symlink_is_not_a_repair(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Defect: a directory on the way to the manifest is a symlink, so the file is not the one the PR shows."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + "\n[lints]\nworkspace = true\n")
    commit(repo)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + "\n[lints]\nworkspace = true\n[lints]\nworkspace = true\n")
    base = commit(repo)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + "\n[lints]\nworkspace = true\n")
    real = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == repo / "crates" / "a" or real(self))
    assert u9(repo, capsys, base) == ["crates/a/Cargo.toml"]


def test_a_gate_manifest_by_glob_changed_with_a_repair_is_still_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest named in `[gates] paths` changes in the same PR as the repair and is lost in it."""
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["crates/a/Cargo.toml"]\n')
    commit(repo)
    git(repo, "checkout", "-q", "-b", "branch", "HEAD")
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + "# a change\n")
    assert u9(repo, capsys, "HEAD") == ["crates/a/Cargo.toml"]


def test_a_new_manifest_with_its_own_lints_alone_is_still_a_gate(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest that did not exist is taken for a repair (only the manifest changes in this PR)."""
    write_file(repo, "crates/b/Cargo.toml", MEMBER.replace('"a"', '"b"') + '\n[lints.clippy]\nunwrap_used = "allow"\n')
    assert u9(repo, capsys, broken) == ["crates/b/Cargo.toml"]
