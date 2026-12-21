"""U9: a manifest that is unreadable in the base can be repaired on its own; nothing else gets that way."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages

CONFIG = '[trace]\njunit = "optional"\ncode = ["**/src/**", "**/Cargo.toml"]\n'
GOOD = '[workspace]\nmembers = ["crates/*"]\n\n[workspace.dependencies]\nserde = "1"\n'
# what two merged PRs left: the same key twice (not valid TOML)
BROKEN = GOOD.replace('serde = "1"\n', 'serde = "1"\nserde = "1"\n')
MEMBER = '[package]\nname = "a"\nversion = "0.1.0"\n'


@pytest.fixture
def broken(repo: Path) -> str:
    """The default branch with a root manifest that no longer parses, committed: the point the repair forks from."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "Cargo.toml", BROKEN)
    write_file(repo, "crates/a/Cargo.toml", MEMBER)
    write_file(repo, "crates/a/src/lib.rs", "pub fn a() {}\n")
    return commit(repo)


def u9(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    return [line.split(":", 1)[0] for line in messages(root, capsys, "--base", base).get("U9", [])]


def test_repair_of_an_unreadable_manifest_alone_passes(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest broken on the default branch cannot be repaired by any PR (the unreadable base counts as a
    change of gate and code at once), so only a merge past the rule can fix it."""
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, broken) == []


def test_repair_of_several_unreadable_manifests_alone_passes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: two manifests broken by the same merge need two PRs, and the first cannot pass."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "Cargo.toml", BROKEN)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + MEMBER.splitlines()[0] + "\n")
    base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "crates/a/Cargo.toml", MEMBER)
    assert u9(repo, capsys, base) == []


def test_repair_together_with_code_is_still_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the repair is a way to hide code (or a loosened lint) in a PR that U9 would otherwise split."""
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "crates/a/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_repair_together_with_a_change_of_another_manifest_is_still_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a readable manifest changes its lints in the same PR as the repair and is not reviewed on its own."""
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + '\n[lints.clippy]\nunwrap_used = "allow"\n')
    assert u9(repo, capsys, broken) == ["Cargo.toml", "crates/a/Cargo.toml"]


def test_repair_together_with_a_gate_file_is_still_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a gate file (a tool policy) rides along with the repair."""
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "clippy.toml", "avoid-breaking-exported-api = false\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml", "clippy.toml"]


def test_a_manifest_that_is_still_unreadable_after_the_change_is_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: any change of an unreadable manifest passes, also one that leaves it unreadable."""
    write_file(repo, "Cargo.toml", BROKEN + '\n[workspace.lints.rust]\nunsafe_code = "allow"\n[\n')
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_a_manifest_that_is_not_utf8_in_the_base_is_not_a_repair(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: bytes outside UTF-8 count as an unreadable manifest too, and hide what was in the base."""
    write_file(repo, ".masz/config.toml", CONFIG)
    (repo / "Cargo.toml").write_bytes(b'[workspace]\nmembers = ["\xff"]\n')
    base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_manifest_readable_at_the_base_is_not_a_repair(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the branch forked while the manifest was broken, the default branch has repaired it since (maybe with
    other lints), and the branch passes as a repair against a version it never compared with."""
    git(repo, "checkout", "-q", "-b", "fixed")
    write_file(repo, "Cargo.toml", GOOD)
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "branch", broken)
    write_file(repo, "Cargo.toml", GOOD + '\n[workspace.lints.rust]\nunsafe_code = "allow"\n')
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_new_manifest_is_not_a_repair(repo: Path, broken: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a manifest that did not exist at the fork passes as a repair of an unreadable one."""
    write_file(repo, "crates/b/Cargo.toml", MEMBER.replace('"a"', '"b"') + '\n[lints.clippy]\nunwrap_used = "allow"\n')
    write_file(repo, "crates/b/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, broken) == ["crates/b/Cargo.toml"]
