"""U4 with two reports: Rust tests in a nextest report, browser tests (pytest, Playwright) in a pytest report."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import MARK, commit, junit, python_test, requirement, spec, write_file

from maszynownia.cli import main

PYTHON_TEST = "tests/browser/test_keys.py"
CLASSNAME = "tests.browser.test_keys"  # as pytest writes it for the file above

RUST = [("demo::api", "login", "passed")]
# pytest-playwright runs a test once per browser; every one of them has to pass.
BROWSER = [(CLASSNAME, "test_keys[chromium]", "passed"), (CLASSNAME, "test_keys[webkit]", "passed")]


@pytest.fixture
def mixed(repo: Path) -> Path:
    """One scenario tested in Rust, one in the browser."""
    scenarios = ("AUTH-001.1 Server", "AUTH-001.2 Keyboard")
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("AUTH-001", "Login", *scenarios)))
    write_file(repo, "Cargo.toml", '[package]\nname = "demo"\nversion = "0.1.0"\nedition = "2021"\n')
    write_file(repo, "tests/api.rs", f"#[test]\nfn login() {{\n    // {MARK} AUTH-001.1\n    assert!(true);\n}}\n")
    write_file(repo, PYTHON_TEST, python_test("test_keys", "AUTH-001.2"))
    commit(repo)
    return repo


def check(
    root: Path,
    capsys: pytest.CaptureFixture[str],
    rust: list[tuple[str, str, str]] | None = None,
    browser: list[tuple[str, str, str]] | None = None,
) -> tuple[int, list[tuple[str, str, str]]]:
    """`masz check` with a report written for each list given: (exit code, (rule, path, message) of each finding)."""
    args: list[str] = []
    for name, cases in (("rust", rust), ("browser", browser)):
        if cases is not None:
            write_file(root, f".masz/tmp/{name}.xml", junit(*cases))
            args += ["--junit", str(root / f".masz/tmp/{name}.xml")]
    code = main(["check", "--json", "--root", str(root), "--base", "HEAD", *args])
    payload = json.loads(capsys.readouterr().out)
    found = [(rule["code"], f["path"], f["message"]) for rule in payload["rules"] for f in rule["findings"]]
    return code, found


def test_both_reports_pass(mixed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a scenario seen only in the browser cannot be covered, so its change can never be closed."""
    assert check(mixed, capsys, RUST, BROWSER) == (0, [])


@pytest.mark.parametrize(
    ("rust", "browser", "uncovered"),
    [(RUST, None, PYTHON_TEST), (None, BROWSER, "tests/api.rs")],
    ids=["no-pytest-report", "no-nextest-report"],
)
def test_report_not_given(
    mixed: Path,
    capsys: pytest.CaptureFixture[str],
    rust: list[tuple[str, str, str]] | None,
    browser: list[tuple[str, str, str]] | None,
    uncovered: str,
) -> None:
    """Defect: CI passes only one of the reports and the scenarios of the other language count as covered."""
    code, found = check(mixed, capsys, rust, browser)
    assert code == 1
    assert [(rule, path) for rule, path, _ in found] == [("U4", uncovered)]
    assert "is not in the JUnit report" in found[0][2]


def test_report_file_missing(mixed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the browser step wrote no report and the reports which exist are judged alone."""
    write_file(mixed, ".masz/tmp/rust.xml", junit(*RUST))
    reports = ["--junit", str(mixed / ".masz/tmp/rust.xml"), "--junit", str(mixed / ".masz/tmp/browser.xml")]
    assert main(["check", "--root", str(mixed), "--base", "HEAD", *reports]) == 1
    assert "U4 --junit: UNMEASURED" in capsys.readouterr().out


@pytest.mark.parametrize("outcome", ["skipped", "failed"])
def test_one_browser_did_not_pass(mixed: Path, capsys: pytest.CaptureFixture[str], outcome: str) -> None:
    """Defect: the pass in one browser hides the skip or failure in the other."""
    code, found = check(mixed, capsys, RUST, [BROWSER[0], (CLASSNAME, "test_keys[webkit]", outcome)])
    assert code == 1
    assert [(rule, path) for rule, path, _ in found] == [("U4", PYTHON_TEST)]
    assert found[0][2].endswith(f"did not pass: {outcome}")


def test_namesake_in_the_other_report_does_not_cover(mixed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a Rust case with the name of the browser test stands in for the pytest report."""
    code, found = check(mixed, capsys, [*RUST, ("demo::api", "test_keys", "passed")])
    assert code == 1
    assert [(rule, path) for rule, path, _ in found] == [("U4", PYTHON_TEST)]
