"""U9 (ADR 0019): the files of the closed gate list and code never change in one diff; other control files give a
note."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages, run

from maszynownia.cli import main

CONFIG = '[trace]\njunit = "optional"\n'

# The list of ADR 0019, spelled out here: dropping a glob from the code must fail a test.
GATE_FILES = [
    ".woodpecker.yaml",
    ".woodpecker.yml",
    ".woodpecker/ci.yaml",
    ".github/workflows/ci.yml",
    ".gitlab-ci.yml",
    ".masz/wersje.toml",
    "sub/.gitleaks.toml",
    "sub/.gitleaksignore",
    "sub/security-ignore.toml",
    "sub/deny.toml",
    ".deny.toml",
    "sub/.trivyignore",
    ".trivyignore.yaml",
    "sub/trivy.yaml",
    ".config/nextest.toml",
    "crates/x/.cargo/config.toml",
    ".cargo/config",
    "g/addons/gut/gut.gd",
    "g/tests/gut_post_run.gd",
    "g/.gutconfig.json",
]
REVIEWED_FILES = [
    "crates/x/clippy.toml",
    ".clippy.toml",
    "rustfmt.toml",
    "crates/x/.rustfmt.toml",
    "ruff.standard.toml",
    "src/ruff.toml",
    ".ruff.toml",
    "mypy.ini",
    "lib/.mypy.ini",
    "web/eslint.config.js",
    "eslint.standard.js",
    ".eslintrc.json",
    ".markdownlint.yaml",
    "standard.toml",
    "tests/docs.rs",
    "g/override.cfg",
    "gdlintrc",
    ".gdlintrc",
    "gdformatrc",
    ".gdformatrc",
]


@pytest.fixture
def base(repo: Path) -> str:
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "src/app.py", "x = 1\n")
    return commit(repo)


def u9(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> list[str]:
    return [line.split(":", 1)[0] for line in messages(root, capsys, *args).get("U9", [])]


def notes(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    """Paths of the `note U9` lines."""
    main(["check", "--json", "--root", str(root), "--base", base])
    rules = json.loads(capsys.readouterr().out)["rules"]
    found = [note for rule in rules if rule["code"] == "U9" for note in rule["notes"]]
    return [note.removeprefix("U9 ").split(":", 1)[0] for note in found]


def test_u9_unknown_base_is_unmeasured(repo: Path, base: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: U9 cannot read the base and passes as if nothing mixed."""
    found = messages(repo, capsys, "--base", "no-such-ref").get("U9", [])
    assert len(found) == 1 and found[0].endswith("(UNMEASURED)")


@pytest.mark.parametrize("gate", GATE_FILES)
def test_u9_every_listed_gate_with_code_is_an_error(
    repo: Path, base: str, capsys: pytest.CaptureFixture[str], gate: str
) -> None:
    """Defect: a file of the closed list (CI, scans, test results) is loosened together with code and passes."""
    write_file(repo, gate, "x\n")
    assert u9(repo, capsys, "--base", base) == []  # alone it is a gate PR of its own
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", base) == [gate]


@pytest.mark.parametrize("control", REVIEWED_FILES)
def test_u9_other_control_file_with_code_passes_with_a_note(
    repo: Path, base: str, capsys: pytest.CaptureFixture[str], control: str
) -> None:
    """Defect: a lint config changes with code and neither an error nor a note tells the reviewer."""
    write_file(repo, control, "x\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", base) == []
    assert notes(repo, capsys, base) == [control]


def test_u9_note_is_printed_by_masz_check(repo: Path, base: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the note exists only in JSON, so the reviewer reading the CI log never sees it."""
    write_file(repo, "clippy.toml", "x\n")
    write_file(repo, "src/app.py", "x = 2\n")
    out = run(repo, capsys, "check", "--base", base)[1]
    assert "note U9 clippy.toml: control file changed, the reviewer judges whether it loosens (then Z3)" in out


@pytest.mark.parametrize(
    ("name", "before", "after"),
    [
        ("Cargo.toml", '[package]\nname = "a"\n', '[package]\nname = "a"\n\n[workspace.lints.rust]\nx = "allow"\n'),
        ("a/Cargo.toml", '[lints.rust]\nunsafe_code = "forbid"\n', '[lints.rust]\nunsafe_code = "warn"\n'),
        ("pyproject.toml", '[tool.ruff.lint]\nselect = ["ALL"]\n', '[tool.ruff.lint]\nselect = ["E"]\n'),
        ("pyproject.toml", "[tool.mypy]\nstrict = true\n", "[tool.mypy]\nstrict = false\n"),
        ("Cargo.toml", "[package\n", '[package]\nname = "a"\n'),  # a broken manifest repaired with code
        ("Cargo.toml", '[package]\nname = "a"\n', "[package\n"),
        ("Cargo.toml", '[lints.rust]\nunsafe_code = "forbid"\n', None),
    ],
)
def test_u9_changed_or_unreadable_lint_tables_give_a_note(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str, before: str, after: str | None
) -> None:
    """Defect: lint tables of a manifest are loosened, broken or deleted with code and nothing tells the reviewer."""
    write_file(repo, ".masz/config.toml", CONFIG + f'code = ["src/**", "{name}"]\n')
    write_file(repo, name, before)
    fork = commit(repo)
    if after is None:
        (repo / name).unlink()
    else:
        write_file(repo, name, after)
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", fork) == []
    assert notes(repo, capsys, fork) == [name]


def test_u9_manifest_that_is_not_utf8_gives_a_note(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a manifest with a broken UTF-8 byte is decoded leniently and reads as unchanged."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "Cargo.toml", '[package]\nname = "a"\n')
    fork = commit(repo)
    (repo / "Cargo.toml").write_bytes(b'[package]\nname = "a"\n# \xff\n')
    assert notes(repo, capsys, fork) == ["Cargo.toml"]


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


def test_u9_deleting_the_config_with_code_is_an_error(
    repo: Path, base: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a PR that removes `.masz/config.toml` counts as one that enters the rules, so its code goes unchecked."""
    (repo / ".masz/config.toml").unlink()
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", base) == [".masz/config.toml"]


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
    assert notes(repo, capsys, fork) == []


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


def test_u9_unreadable_config_at_the_fork_is_unmeasured(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the fork's config is broken TOML, its globs are silently dropped and a code-plus-gate PR passes."""
    write_file(repo, ".masz/config.toml", "[trace\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    found = messages(repo, capsys, "--base", fork).get("U9", [])
    assert found == [f".masz/config.toml: {found[0].split(': ', 1)[1]}"] and found[0].endswith("(UNMEASURED)")


@pytest.mark.parametrize(
    "old",
    [b'[trace]\ncode = "lib/**"\n', b'[gates]\npaths = "tools/*"\n', b"# \xff\n[trace]\n"],
)
def test_u9_mistyped_or_undecodable_old_config_is_unmeasured(
    repo: Path, capsys: pytest.CaptureFixture[str], old: bytes
) -> None:
    """Defect: the fork's config cannot give its globs and they are silently replaced by the defaults."""
    (repo / ".masz").mkdir(exist_ok=True)
    (repo / ".masz/config.toml").write_bytes(old)
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    found = messages(repo, capsys, "--base", fork).get("U9", [])
    assert len(found) == 1 and found[0].endswith("(UNMEASURED)")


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
    write_file(repo, "deny.toml", "[bans]\n")
    write_file(repo, "src/config/tests.rs", "#[test]\nfn a() {}\n")
    write_file(repo, "tests/docs.rs", "#[test]\nfn b() {}\n")
    assert u9(repo, capsys, "--base", fork) == []  # tests/docs.rs is a test, so no code changed


def test_u9_widening_tests_in_the_same_pr_does_not_hide_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the PR adds `src/**` to `[trace] tests`, so its code counts as tests and passes with the gate."""
    write_file(repo, ".masz/config.toml", RUST)
    write_file(repo, "src/lib.rs", "pub fn f() {}\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", RUST.replace('tests = ["', 'tests = ["src/**", "'))
    write_file(repo, "src/lib.rs", "pub fn g() {}\n")
    assert u9(repo, capsys, "--base", fork) == [".masz/config.toml"]


def test_u9_code_that_is_also_a_gate_still_counts_as_code(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `[gates] paths` covering `src/**` turns code into gates and U9 sees no code."""
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "src/app.py", "x = 1\n")
    fork = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["src/**"]\n')
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", fork) == [".masz/config.toml", "src/app.py"]


def test_u9_branch_forked_before_adoption_is_not_exempt(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base already has `.masz/config.toml`, a branch forked earlier claims the adoption exemption."""
    write_file(repo, "src/app.py", "x = 1\n")
    old = commit(repo)
    write_file(repo, ".masz/config.toml", CONFIG)
    adopted = commit(repo)
    git(repo, "checkout", "-q", "-b", "late", old)
    write_file(repo, "deny.toml", "x\n")
    write_file(repo, "src/app.py", "x = 2\n")
    assert u9(repo, capsys, "--base", adopted) == ["deny.toml"]


def test_u9_globs_of_the_base_count_too(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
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


def test_u9_one_file_that_is_gate_and_code_passes_alone(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a file that is both a `[gates] paths` glob and code can never change, even alone."""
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
