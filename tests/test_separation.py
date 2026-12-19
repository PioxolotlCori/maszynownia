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
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, ".woodpecker.yaml", "steps: []\n")
    write_file(repo, "deny.toml", "[bans]\n")
    fork = commit(repo)
    (repo / ".woodpecker.yaml").unlink()
    git(repo, "mv", "deny.toml", "deny.old")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == [".woodpecker.yaml", "deny.toml"]


def test_u9_target_of_a_symlinked_gate_is_a_gate(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: ruff.toml links to lint/rules.toml; editing the target with code loosens the gate unseen."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "lint/rules.toml", "select = []\n")
    commit(repo)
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


def test_u9_no_false_alarm_for_retro_debt_and_dependencies(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a normal PR (code with its retrospective, debt paid by a new test, a dependency bump) fails U9."""
    write_file(repo, ".masz/config.toml", CONFIG + 'code = ["**/src/**", "Cargo.toml"]\n')
    write_file(repo, ".masz/baseline.json", '[{"code": "U2", "path": "x", "key": "A-001.1"}]\n')
    write_file(
        repo, "Cargo.toml", '[package]\nname = "a"\n\n[dependencies]\nx = "1"\n\n[lints.rust]\nunsafe_code = "forbid"\n'
    )
    fork = commit(repo)
    write_file(repo, ".masz/retro/2026-12-19-logout.md", "# Retro\n")
    write_file(repo, ".masz/baseline.json", "[]\n")
    write_file(repo, "src/config/tests.rs", "#[test]\nfn a() {}\n")
    write_file(
        repo, "Cargo.toml", '[package]\nname = "a"\n\n[dependencies]\nx = "2"\n\n[lints.rust]\nunsafe_code = "forbid"\n'
    )
    assert u9(repo, capsys, "--base", fork) == []


def test_u9_symlinked_gate_directories_and_chains(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `.github` links to infra/gh, or ruff.toml links through a chain; editing the targets with code passes."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "infra/gh/workflows/ci.yml", "on: push\n")
    write_file(repo, "lint/rules.toml", "select = []\n")
    commit(repo)
    _link(repo, ".github", "infra/gh")
    _link(repo, "lint/current.toml", "rules.toml")
    _link(repo, "ruff.toml", "lint/current.toml")
    fork = git(repo, "rev-parse", "HEAD")
    write_file(repo, "infra/gh/workflows/ci.yml", "on: [push]\n")
    write_file(repo, "lint/rules.toml", 'select = ["ALL"]\n')
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == ["infra/gh/workflows/ci.yml", "lint/rules.toml"]


def test_u9_adoption_is_exempt_and_an_old_fork_config_counts(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: entering the rules (no config at the fork) fails U9, or an outdated fork config lets `code` shrink."""
    fork = commit(repo) if git(repo, "status", "--porcelain") else git(repo, "rev-parse", "HEAD")
    write_file(repo, ".masz/config.toml", CONFIG + "code = []\n")
    write_file(repo, ".woodpecker.yaml", "steps: []\n")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == []  # the adoption PR moves gates and code together
    write_file(repo, ".masz/config.toml", '[klasy]\nagent_scala_k3 = []\n\n[gates]\npaths = ["tools/lint.sh"]\n')
    write_file(repo, "src/app.py", "x = 0\n")
    old = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "tools/lint.sh", "exit 0\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", old) == [".masz/config.toml", "tools/lint.sh"]


def test_u9_manifest_that_is_not_utf8_is_unreadable(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a manifest with a broken UTF-8 byte is decoded leniently, parsed as unchanged, and passes with code."""
    write_file(repo, ".masz/config.toml", CONFIG + 'code = ["src/**", "Cargo.toml"]\n')
    write_file(repo, "Cargo.toml", '[package]\nname = "a"\n')
    fork = commit(repo)
    (repo / "Cargo.toml").write_bytes(b'[package]\nname = "a"\n# \xff\n')
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == ["Cargo.toml"]


def test_u9_unreadable_config_at_the_fork_is_unmeasured(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the fork's config is broken TOML, its globs are silently dropped and a code-plus-gate PR passes."""
    write_file(repo, ".masz/config.toml", "[trace\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    found = messages(repo, capsys, "--base", fork).get("U9", [])
    assert found == [f".masz/config.toml: {found[0].split(': ', 1)[1]}"] and found[0].endswith("(UNMEASURED)")


def _retarget(repo: Path, link: str, target: str) -> None:
    """Point an existing symlink entry at another target in the index and the working tree (not committed)."""
    executable = shutil.which("git")
    assert executable is not None
    hashed = subprocess.run(
        [executable, "-C", str(repo), "hash-object", "-w", "--stdin"],
        input=target,
        text=True,
        check=True,
        capture_output=True,
    )
    git(repo, "update-index", "--cacheinfo", f"120000,{hashed.stdout.strip()},{link}")
    git(repo, "checkout", "--", link)


def test_u9_removed_or_retargeted_gate_directory_link(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the `.github` link (the CI pipeline) is removed or pointed elsewhere together with code, unseen."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "infra/gh/workflows/ci.yml", "on: push\n")
    write_file(repo, "infra/off/README.md", "# off\n")
    commit(repo)
    _link(repo, ".github", "infra/gh")
    fork = git(repo, "rev-parse", "HEAD")
    _retarget(repo, ".github", "infra/off")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == [".github"]
    git(repo, "rm", "-q", "--cached", ".github")
    (repo / ".github").unlink()
    assert u9(repo, capsys, "--base", fork) == [".github"]


def test_u9_retargeted_link_inside_a_chain(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `.github -> ci/active -> ci/v1`; switching `ci/active` to an empty version with code passes U9."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "ci/v1/workflows/ci.yml", "on: push\n")
    write_file(repo, "ci/v2/README.md", "# none\n")
    commit(repo)
    _link(repo, "ci/active", "v1")
    _link(repo, ".github", "ci/active")
    fork = git(repo, "rev-parse", "HEAD")
    _retarget(repo, "ci/active", "v2")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == ["ci/active"]


def test_u9_any_changed_symlink_with_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a symlink outside the gate globs changes with code and points a gate somewhere else."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "README.md", "# a\n")
    commit(repo)
    _link(repo, "docs/index.md", "../README.md")
    fork = git(repo, "rev-parse", "HEAD")
    _retarget(repo, "docs/index.md", "../LICENSE")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == ["docs/index.md"]
    git(repo, "reset", "-q", "--hard")
    write_file(repo, "README.md", "# b\n")  # a symlink target is a gate too, whatever it holds
    write_file(repo, "src/app.py", "x = 3\n")
    assert u9(repo, capsys, "--base", fork) == ["README.md"]


def test_u9_config_behind_a_symlink_at_the_fork_is_unmeasured(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `.masz` links elsewhere, the fork config reads as missing and the adoption exemption skips U9."""
    write_file(repo, "rules/config.toml", CONFIG)
    commit(repo)
    _link(repo, ".masz", "rules")
    fork = git(repo, "rev-parse", "HEAD")
    write_file(repo, "src/app.py", "x = 1\n")
    found = messages(repo, capsys, "--base", fork).get("U9", [])
    assert len(found) == 1 and found[0].startswith(".masz/config.toml") and found[0].endswith("(UNMEASURED)")


RUST = CONFIG + 'code = ["src/**"]\ntests = ["src/**/tests.rs", "tests/**"]\n'


def test_u9_test_files_are_not_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a gate PR with its own test (`src/**/tests.rs`) fails U9 as if it changed code."""
    write_file(repo, ".masz/config.toml", RUST)
    write_file(repo, "src/lib.rs", "pub fn f() {}\n")
    fork = commit(repo)
    write_file(repo, "clippy.toml", 'msrv = "1.100"\n')
    write_file(repo, "src/config/tests.rs", "#[test]\nfn a() {}\n")
    write_file(repo, "tests/docs.rs", "#[test]\nfn b() {}\n")
    assert u9(repo, capsys, "--base", fork) == []  # tests/docs.rs is a gate, but no code changed


def test_u9_widening_tests_in_the_same_pr_does_not_hide_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the PR adds `src/**` to `[trace] tests`, so its code counts as tests and passes with the gate."""
    write_file(repo, ".masz/config.toml", RUST)
    write_file(repo, "src/lib.rs", "pub fn f() {}\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", RUST.replace('tests = ["', 'tests = ["src/**", "'))
    write_file(repo, "src/lib.rs", "pub fn g() {}\n")
    assert u9(repo, capsys, "--base", fork) == [".masz/config.toml"]


def test_u9_code_that_is_also_a_gate_still_counts_as_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a link to `src`, or `[gates] paths` covering `src/**`, turns code into gates and U9 sees no code."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "src/app.py", "x = 1\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["src/**"]\n')
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", fork) == [".masz/config.toml", "src/app.py"]
    git(repo, "checkout", "-q", "--", ".masz/config.toml")
    _link(repo, "code", "src")
    write_file(repo, "clippy.toml", "x\n")
    assert u9(repo, capsys, "--base", fork) == ["clippy.toml", "code", "src/app.py"]


def test_u9_link_to_the_root_and_dotdot_after_a_linked_directory(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: `.github -> .` or `ruff.toml -> b/../rules.toml` with `b -> d1/d2` resolve wrongly and hide a gate."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "workflows/ci.yml", "on: push\n")
    write_file(repo, "d1/d2/x.txt", "x\n")
    write_file(repo, "d1/rules.toml", "select = []\n")
    commit(repo)
    _link(repo, "b", "d1/d2")
    _link(repo, "ruff.toml", "b/../rules.toml")
    fork = git(repo, "rev-parse", "HEAD")
    write_file(repo, "d1/rules.toml", 'select = ["ALL"]\n')
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == ["d1/rules.toml"]
    git(repo, "checkout", "-q", "--", "d1/rules.toml")
    _link(repo, ".github", ".")
    root = git(repo, "rev-parse", "HEAD")
    write_file(repo, "workflows/ci.yml", "on: [push]\n")
    assert "workflows/ci.yml" in u9(repo, capsys, "--base", root)


def test_u9_branch_forked_before_adoption_is_not_exempt(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base already has `.masz/config.toml`, a branch forked earlier claims the adoption exemption."""
    write_file(repo, "src/app.py", "x = 1\n")
    old = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    adopted = commit(repo)
    git(repo, "checkout", "-q", "-b", "late", old)
    write_file(repo, "clippy.toml", "x\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", adopted) == ["clippy.toml"]


def test_u9_globs_and_links_of_the_base_count_too(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base added `[gates] paths` after the branch forked; the old branch edits that gate with code."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "tools/lint.sh", "exit 1\n")
    old = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["tools/lint.sh"]\n')
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "late", old)
    write_file(repo, "tools/lint.sh", "exit 0\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", base) == ["tools/lint.sh"]


def test_u9_a_whole_gate_manifest_alone_passes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a manifest that is a gate as a whole (a `[gates] paths` glob) and code can never change, even alone."""
    gated = CONFIG + 'code = ["src/**", "Cargo.toml"]\n\n[gates]\npaths = ["Cargo.toml"]\n'
    write_file(repo, ".masz/config.toml", gated)
    write_file(repo, "Cargo.toml", '[package]\nname = "a"\n')
    fork = commit(repo)
    write_file(repo, "Cargo.toml", '[package]\nname = "a"\n\n[dependencies]\nx = "1"\n')
    assert u9(repo, capsys, "--base", fork) == []


def test_u9_masz_directory_without_config_is_still_adoption(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base has `.masz/` (a retrospective) but no config, and the adoption PR is denied the exemption."""
    write_file(repo, ".masz/retro/old.md", "# Retro\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, ".woodpecker.yaml", "steps: []\n")
    write_file(repo, "src/app.py", "x = 1\n")
    assert u9(repo, capsys, "--base", fork) == []
