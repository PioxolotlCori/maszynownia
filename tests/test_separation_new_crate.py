"""U9: a new crate that only inherits the workspace lints comes with its code; other lint changes are gates."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages

from maszynownia.common import open_repo
from maszynownia.trace.separation import _manifest_change
from maszynownia.trace.separation_toml import LINT_TABLES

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


@pytest.mark.parametrize(
    "lints",
    [INHERIT, "\nlints = { workspace = true }\n", "\nlints.workspace = true\n"],
    ids=["table", "inline-table", "dotted-key"],
)
def test_new_crate_inheriting_workspace_lints_comes_with_its_code(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str], lints: str
) -> None:
    """Defect: a new crate cannot be added at all - without `[lints]` the workspace test fails, with it U9 does."""
    write_file(repo, MANIFEST, PACKAGE + lints)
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


def _new_crate(repo: Path, manifest: str = MANIFEST, text: str = PACKAGE + INHERIT) -> None:
    write_file(repo, manifest, text)
    write_file(repo, str(Path(manifest).parent / "src/lib.rs"), "pub fn b() {}\n")


@pytest.mark.parametrize(
    "text",
    [
        PACKAGE.replace('version = "0.1.0"', 'version = "0.1.0"\nworkspace = "../other"') + INHERIT,
        "workspace = { members = [] }\n" + PACKAGE + INHERIT,
        PACKAGE + INHERIT + "\n[workspace]\n",
        PACKAGE + "\n[lints\nworkspace = true\n",
        PACKAGE + INHERIT + INHERIT,
    ],
    ids=["package-workspace", "top-level-workspace", "own-workspace", "broken-toml", "duplicate-lints"],
)
def test_new_crate_that_redirects_or_breaks_inheritance_is_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    """Defect: a new manifest points its inheritance at another workspace, opens its own, or cannot be parsed."""
    _new_crate(repo, text=text)
    assert u9(repo, capsys, fork) == [MANIFEST]


def test_new_crate_under_a_nested_workspace_is_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a crate inherits the looser lints of a nested workspace, not the root policy, and passes with code."""
    write_file(
        repo, "nested/Cargo.toml", '[workspace]\nmembers = ["b"]\n\n[workspace.lints.rust]\nunsafe_code = "allow"\n'
    )
    fork_nested = commit(repo)
    _new_crate(repo, "nested/b/Cargo.toml")
    assert u9(repo, capsys, fork_nested) == ["nested/b/Cargo.toml"]


def test_root_manifest_and_root_without_lint_policy_are_gates(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the root manifest itself, or a crate of a workspace without a lint policy, passes as inheriting."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "README.md", "x\n")
    start = commit(repo)
    _new_crate(repo, "Cargo.toml")
    assert u9(repo, capsys, start) == ["Cargo.toml"]
    write_file(repo, "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n')
    no_policy = commit(repo)
    _new_crate(repo)
    assert u9(repo, capsys, no_policy) == [MANIFEST]


def test_moved_crate_that_gains_lints_is_a_gate(repo: Path, fork: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `git mv` of a crate adds `[lints]` on the way and the moved manifest passes as a new one."""
    git(repo, "mv", "crates/a", "crates/c")
    write_file(repo, "crates/c/Cargo.toml", '[package]\nname = "a"\nversion = "0.1.0"\n' + INHERIT)
    write_file(repo, "crates/c/src/lib.rs", "pub fn c() {}\n")
    assert u9(repo, capsys, fork) == ["crates/c/Cargo.toml"]


def test_manifest_not_utf8_in_the_tree_or_at_the_base_is_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest with a broken UTF-8 byte (now or at the base) is decoded leniently and passes with code."""
    _new_crate(repo)
    (repo / MANIFEST).write_bytes(b'[package]\nname = "b\xff"\n\n[lints]\nworkspace = true\n')
    assert u9(repo, capsys, fork) == [MANIFEST]
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "late", fork)
    _new_crate(repo)
    assert u9(repo, capsys, base) == [MANIFEST]


def test_new_pyproject_with_lints_and_gated_cargo_stay_gates(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the exception leaks to pyproject.toml or to a Cargo.toml that `[gates] paths` names as a gate."""
    write_file(repo, ".masz/config.toml", CONFIG.replace('"**/Cargo.toml"]', '"**/Cargo.toml", "**/pyproject.toml"]'))
    gated = commit(repo)
    write_file(repo, "tool/pyproject.toml", '[project]\nname = "t"\n' + INHERIT + "\n[tool.ruff]\nline-length = 200\n")
    write_file(repo, "tool/src/t.py", "x = 1\n")
    assert u9(repo, capsys, gated) == ["tool/pyproject.toml"]
    git(repo, "checkout", "-q", "--", ".")
    git(repo, "clean", "-qfd")
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["crates/b/Cargo.toml"]\n')
    with_gate = commit(repo)
    _new_crate(repo)
    assert MANIFEST in u9(repo, capsys, with_gate)


def test_new_crate_through_a_directory_symlink_is_a_gate(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a crate directory that is a symlink (tracked) passes as a new inheriting crate with its code."""
    _new_crate(repo, "shared/b/Cargo.toml")
    _link(repo, "crates/b", "../shared/b")
    assert u9(repo, capsys, fork) != []


@pytest.mark.parametrize("linked", [MANIFEST, "crates/b"], ids=["manifest", "directory"])
def test_manifest_or_directory_symlink_on_disk_is_a_gate(
    repo: Path, fork: str, monkeypatch: pytest.MonkeyPatch, linked: str
) -> None:
    """Defect: an untracked manifest reached through a symlink on disk is read through the link and passes as new.

    The checkout may not be able to create symlinks, so the file system answer is simulated for that one path.
    """
    _new_crate(repo)
    opened = open_repo(repo)
    target = opened.root / linked
    real = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == target or real(self))
    tables = LINT_TABLES["Cargo.toml"]
    assert _manifest_change(opened, (fork,), MANIFEST, tables, moved=False) == (True, True)
    monkeypatch.setattr(Path, "is_symlink", real)
    assert _manifest_change(opened, (fork,), MANIFEST, tables, moved=False) == (False, True)


def test_manifest_replaced_by_a_directory_counts_as_moved(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest deleted and replaced by a directory of the same name hides a moved crate from the check."""
    git(repo, "rm", "-q", "crates/a/Cargo.toml")
    write_file(repo, "crates/a/Cargo.toml/keep", "x\n")
    _new_crate(repo)
    assert MANIFEST in u9(repo, capsys, fork)


def test_ancestor_manifest_that_is_a_symlink_disables_the_exception(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: an ancestor manifest linked to another workspace is skipped and its looser lints are inherited."""
    write_file(repo, "other/Cargo.toml", '[workspace]\nmembers = []\n\n[workspace.lints.rust]\nunsafe_code = "allow"\n')
    commit(repo)
    _link(repo, "nested/Cargo.toml", "../other/Cargo.toml")
    linked = git(repo, "rev-parse", "HEAD").strip()
    _new_crate(repo, "nested/b/Cargo.toml")
    assert "nested/b/Cargo.toml" in u9(repo, capsys, linked)


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("Cargo.toml", "[workspace\n"),
        ("Cargo.toml", '[workspace]\nmembers = ["crates/*"]\nlints = "strict"\n'),
        ("Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n'),
        ("crates/Cargo.toml", "[package\n"),
    ],
    ids=["root-broken", "root-lints-not-a-table", "root-without-lints", "ancestor-broken"],
)
def test_unreadable_root_or_ancestor_disables_the_exception(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str], path: str, text: str
) -> None:
    """Defect: a root or ancestor manifest that cannot be read is treated as harmless and the new crate passes."""
    write_file(repo, path, text)
    changed = commit(repo)
    _new_crate(repo)
    assert u9(repo, capsys, changed) == [MANIFEST]


def test_root_or_ancestor_that_is_not_utf8_disables_the_exception(
    repo: Path, fork: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a root or ancestor manifest with a broken UTF-8 byte is skipped and the new crate passes."""
    for path in ("Cargo.toml", "crates/Cargo.toml"):
        git(repo, "checkout", "-q", "-B", f"case-{path.count('/')}", fork)
        (repo / path).write_bytes(b'[package]\nname = "x\xff"\n')
        changed = commit(repo)
        _new_crate(repo)
        assert u9(repo, capsys, changed) == [MANIFEST], path
        git(repo, "clean", "-qfd")
