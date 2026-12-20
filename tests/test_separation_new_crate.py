"""U9: a new crate that only inherits the workspace lints comes with its code; other lint changes are gates."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages

CONFIG = '[trace]\njunit = "optional"\ncode = ["**/src/**", "**/Cargo.toml"]\n'
ROOT = '[workspace]\nmembers = ["crates/*"]\n\n[workspace.lints.rust]\nunsafe_code = "forbid"\n'
PACKAGE = '[package]\nname = "b"\nversion = "0.1.0"\n\n[dependencies]\nserde = "1"\n'
INHERIT = "\n[lints]\nworkspace = true\n"
MANIFEST = "crates/b/Cargo.toml"


@pytest.fixture
def fork(repo: Path) -> str:
    """A workspace with its lints and one member, committed: the point the branch forks from."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "Cargo.toml", ROOT)
    write_file(repo, "crates/a/Cargo.toml", '[package]\nname = "a"\nversion = "0.1.0"\n')
    write_file(repo, "crates/a/src/lib.rs", "pub fn a() {}\n")
    return commit(repo)


def u9(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    return [line.split(":", 1)[0] for line in messages(root, capsys, "--base", base).get("U9", [])]


def test_new_crate_inheriting_workspace_lints_comes_with_its_code(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a new crate cannot be added at all - without `[lints]` the workspace test fails, with it U9 does."""
    write_file(repo, MANIFEST, PACKAGE + INHERIT)
    write_file(repo, "crates/b/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, fork) == []


@pytest.mark.parametrize(
    "lints",
    [
        '\n[lints.clippy]\nunwrap_used = "allow"\n',
        "\n[lints]\nworkspace = false\n",
        '\n[lints]\nworkspace = true\nrust = { unsafe_code = "allow" }\n',
        INHERIT + '\n[lints.rust]\nunsafe_code = "allow"\n',
        INHERIT + '\n[workspace.lints.rust]\nunsafe_code = "allow"\n',
        "\n[lints]\nworkspace = 1\n",
        "\n[lints]\n",
    ],
    ids=["own-lints", "workspace-false", "extra-key", "extra-table", "workspace-lints", "not-a-bool", "empty"],
)
def test_new_crate_with_other_lints_is_still_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str], lints: str
) -> None:
    """Defect: a new manifest brings its own (looser) lints with code and passes as a plain new crate."""
    write_file(repo, MANIFEST, PACKAGE + lints)
    write_file(repo, "crates/b/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, fork) == [MANIFEST]


def test_existing_manifest_that_starts_inheriting_is_still_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: an existing manifest changes its lint table (to inherit) together with code and nobody reviews it."""
    write_file(repo, "crates/a/Cargo.toml", '[package]\nname = "a"\nversion = "0.1.0"\n' + INHERIT)
    write_file(repo, "crates/a/src/lib.rs", "pub fn a2() {}\n")
    assert u9(repo, capsys, fork) == ["crates/a/Cargo.toml"]


def test_manifest_that_exists_at_the_base_is_not_new(repo: Path, fork: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base added the manifest after the branch forked; the branch rewrites it as if it were new."""
    write_file(repo, MANIFEST, PACKAGE + '\n[lints.rust]\nunsafe_code = "forbid"\n')
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "late", fork)
    write_file(repo, MANIFEST, PACKAGE + INHERIT)
    write_file(repo, "crates/b/src/lib.rs", "pub fn b() {}\n")
    assert u9(repo, capsys, base) == [MANIFEST]


def _link(repo: Path, link: str, target: str) -> None:
    """Commit a symlink entry `link -> target` (works where the checkout cannot create symlinks)."""
    executable = shutil.which("git")
    assert executable is not None
    hashed = subprocess.run(
        [executable, "-C", str(repo), "hash-object", "-w", "--stdin"],
        input=target,
        text=True,
        check=True,
        capture_output=True,
    )
    git(repo, "update-index", "--add", "--cacheinfo", f"120000,{hashed.stdout.strip()},{link}")
    git(repo, "commit", "-q", "-m", f"link {link}")
    git(repo, "checkout", "--", link)


def test_new_manifest_behind_a_symlink_is_still_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a new manifest that is a symlink to an inheriting file passes with code, though symlinks are gates."""
    write_file(repo, "shared/member.toml", PACKAGE + INHERIT)
    write_file(repo, "crates/b/src/lib.rs", "pub fn b() {}\n")
    _link(repo, MANIFEST, "../../shared/member.toml")
    assert MANIFEST in u9(repo, capsys, fork)
