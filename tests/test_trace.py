"""Trace rules U1-U4 and U6: IDs, scenario <-> test markers, JUnit results, tasks covering delta scenarios."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import MARK, commit, junit, python_test, requirement, spec, write_file

from maszynownia.cli import main

LOGIN = requirement("AUTH-001", "Login", "AUTH-001.1 Good password", "AUTH-001.2 Bad password")
LOGIN_TESTS = python_test("test_good", "AUTH-001.1") + python_test("test_bad", "AUTH-001.2")
DELTA = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")


def check(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, list[tuple[str, str, str]]]:
    code = main(["check", "--json", "--root", str(root), *args])
    payload = json.loads(capsys.readouterr().out)
    found = [(rule["code"], f["path"], f["status"]) for rule in payload["rules"] for f in rule["findings"]]
    return code, found


@pytest.fixture
def traced(repo: Path) -> Path:
    """The layout repo plus one spec whose scenarios are all tested, and a passing JUnit report."""
    write_file(repo, "openspec/specs/auth/spec.md", spec(LOGIN))
    write_file(repo, "tests/test_auth.py", LOGIN_TESTS)
    write_file(
        repo,
        ".masz/tmp/junit.xml",
        junit(("tests.test_auth", "test_good", "passed"), ("tests.test_auth", "test_bad", "passed")),
    )
    commit(repo)
    return repo


def junit_arg(repo: Path) -> tuple[str, str]:
    return "--junit", str(repo / ".masz/tmp/junit.xml")


def test_traced_repo_passes(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a trace rule fires on a fully traced repo, so the gate is always red and gets ignored."""
    assert check(traced, capsys, "--base", "HEAD", *junit_arg(traced)) == (0, [])


def test_u1_catches_missing_and_duplicate_ids(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: requirements without an ID, a reused ID or unnumbered scenarios break every link to tests."""
    other = requirement("AUTH-001", "Login again", "AUTH-001.3 Third")
    no_id = requirement(None, "Anonymous", "Some scenario")
    write_file(traced, "openspec/specs/auth/spec.md", spec(LOGIN, other, no_id))
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert [f for f in found if f[0] == "U1"] == [("U1", "openspec/specs/auth/spec.md", "ERROR")] * 3


def test_u1_modified_delta_must_repeat_id(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a MODIFIED delta without the `**ID**:` line; OpenSpec archive silently drops the ID (ADR 0004)."""
    delta = "## MODIFIED Requirements\n\n" + requirement(None, "Login", "AUTH-001.1 Good password")
    write_file(traced, "openspec/changes/fix-login/specs/auth/spec.md", delta)
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert ("U1", "openspec/changes/fix-login/specs/auth/spec.md", "ERROR") in found


def test_u1_modified_delta_keeping_id_passes(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a correct MODIFIED block (same ID, same scenario IDs) is reported as a duplicate."""
    write_file(traced, "openspec/changes/fix-login/specs/auth/spec.md", "## MODIFIED Requirements\n\n" + LOGIN)
    assert check(traced, capsys, "--base", "HEAD", *junit_arg(traced)) == (0, [])


def test_u1_prefix_belongs_to_one_capability(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a new capability reuses another capability's ID prefix, so `AUTH-002` no longer says where it lives."""
    delta = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Invoice", "AUTH-002.1 Invoice is sent")
    write_file(traced, "openspec/changes/add-billing/specs/billing/spec.md", delta)
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U1", "openspec/changes/add-billing/specs/billing/spec.md", "ERROR")]


def test_u2_scenario_without_test(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an agreed scenario has no test, so nothing proves the behaviour holds."""
    write_file(traced, "tests/test_auth.py", python_test("test_good", "AUTH-001.1"))
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U2", "openspec/specs/auth/spec.md", "ERROR")]


def test_u3_orphaned_marker(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a test still claims a scenario that was removed or renumbered, so coverage is overstated."""
    write_file(traced, "tests/test_extra.py", python_test("test_gone", "AUTH-009.1"))
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert ("U3", "tests/test_extra.py", "ERROR") in found


def test_u4_skipped_or_missing_test_fails(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a marked test exists but is skipped or never ran, and the scenario still counts as proven."""
    write_file(traced, ".masz/tmp/junit.xml", junit(("tests.test_auth", "test_good", "skipped")))
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U4", "tests/test_auth.py", "ERROR"), ("U4", "tests/test_auth.py", "ERROR")]


def test_u4_without_junit_is_unmeasured(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: CI omits --junit and test results are silently not checked (not measured must never pass)."""
    assert check(traced, capsys, "--base", "HEAD") == (1, [("U4", "--junit", "UNMEASURED")])


@pytest.mark.parametrize("switch", ["config", "flag"])
def test_u4_optional_junit_for_local_runs(traced: Path, capsys: pytest.CaptureFixture[str], switch: str) -> None:
    """Defect: the local mode switch (config or --local) is ignored, so every local run without a report is red."""
    if switch == "config":
        write_file(traced, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    args = ("--local",) if switch == "flag" else ()
    assert check(traced, capsys, "--base", "HEAD", *args) == (0, [])


def test_u4_broken_junit_is_unmeasured(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an unreadable report is treated as having no failures."""
    write_file(traced, ".masz/tmp/junit.xml", "<testsuite><testcase")
    assert check(traced, capsys, "--base", "HEAD", *junit_arg(traced)) == (1, [("U4", "--junit", "UNMEASURED")])


def test_u4_matches_id_in_test_name(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: JS-style tests that carry the ID in their title (no function name) are never matched."""
    write_file(traced, "tests/test_auth.py", "")
    write_file(
        traced,
        "tests/auth.test.ts",
        f"it('{MARK} AUTH-001.1 good', () => {{}});\nit('{MARK} AUTH-001.2 bad', () => {{}});\n",
    )
    report = junit(("auth", f"{MARK} AUTH-001.1 good", "passed"), ("auth", f"{MARK} AUTH-001.2 bad", "failed"))
    write_file(traced, ".masz/tmp/junit.xml", report)
    assert check(traced, capsys, "--base", "HEAD", *junit_arg(traced)) == (1, [("U4", "tests/auth.test.ts", "ERROR")])


def test_u6_delta_scenario_without_task(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a scenario agreed in the spec gets lost between the spec and the plan."""
    write_file(traced, "openspec/changes/logout/specs/auth/spec.md", DELTA)
    write_file(traced, "openspec/changes/logout/tasks.md", "## 1. Build\n\n- [ ] 1.1 Logout endpoint\n")
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U6", "openspec/changes/logout/tasks.md", "ERROR")]


def test_u6_archived_change_with_open_tasks(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change is archived (closed) while some of its tasks were never done."""
    write_file(traced, "openspec/changes/archive/2026-12-14-logout/tasks.md", "- [x] 1.1 done\n- [ ] 1.2 open\n")
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert ("U6", "openspec/changes/archive/2026-12-14-logout/tasks.md", "ERROR") in found


def test_u6_scenario_id_in_sub_bullet_is_reported(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a scenario ID written in a sub-bullet of a task is silently not counted, the plan looks covered."""
    write_file(traced, "openspec/changes/logout/specs/auth/spec.md", DELTA)
    tasks = "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n  - also checks AUTH-002.2\n"
    write_file(traced, "openspec/changes/logout/tasks.md", tasks)
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U6", "openspec/changes/logout/tasks.md", "ERROR")]


def open_change(root: Path, tasks: str, result: str | None = None) -> None:
    """An open `logout` change with one delta scenario; `result` also writes its marked test and that JUnit outcome."""
    write_file(root, "openspec/changes/logout/specs/auth/spec.md", DELTA)
    write_file(root, "openspec/changes/logout/tasks.md", tasks)
    if result is None:
        return
    write_file(root, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    cases = [("tests.test_auth", "test_good", "passed"), ("tests.test_auth", "test_bad", "passed")]
    write_file(root, ".masz/tmp/junit.xml", junit(*cases, ("tests.test_logout", "test_logout", result)))


TICKED = "- [x] 1.1 Logout endpoint (AUTH-002.1)\n- [x] 1.2 Logout button (AUTH-002.1)\n- [ ] 1.3 Docs\n"


def test_u6_ticked_task_without_test(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a task is ticked as done although no test proves its scenario, so the build looks finished."""
    open_change(traced, TICKED)
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U6", "openspec/changes/logout/tasks.md", "ERROR")]


@pytest.mark.parametrize(("tick", "result"), [(" ", None), ("x", "passed")])
def test_u6_unticked_or_tested_task_passes(
    traced: Path, capsys: pytest.CaptureFixture[str], tick: str, result: str | None
) -> None:
    """Defect: planned but unbuilt work, or a tested task, is reported, so a change can never be built in steps."""
    open_change(traced, f"- [{tick}] 1.1 Logout endpoint (AUTH-002.1)\n- [ ] 1.2 Docs\n", result)
    assert check(traced, capsys, "--base", "HEAD", *junit_arg(traced)) == (0, [])


def test_u4_ticked_task_with_skipped_test(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a skipped test is enough to tick a task, so its scenario is never proven."""
    open_change(traced, TICKED, "skipped")
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U4", "tests/test_logout.py", "ERROR")]


def test_u6_ticked_task_without_test_is_not_debt(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the missing test of a ticked task is written into the baseline and silently accepted."""
    open_change(traced, TICKED)
    assert main(["baseline", "--write", "--root", str(traced)]) == 0
    capsys.readouterr()
    assert json.loads((traced / ".masz/baseline.json").read_text(encoding="utf-8")) == []
    code, found = check(traced, capsys, "--base", "HEAD", *junit_arg(traced))
    assert code == 1
    assert found == [("U6", "openspec/changes/logout/tasks.md", "ERROR")]


def test_stan_shows_delta_scenario_coverage(traced: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `masz stan` hides which scenarios of an open change have a passing test, so building is blind."""
    delta = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Ends", "AUTH-002.2 Twice")
    write_file(traced, "openspec/changes/logout/specs/auth/spec.md", delta)
    write_file(traced, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    write_file(traced, ".masz/tmp/junit.xml", junit(("tests.test_logout", "test_logout", "failed")))
    assert main(["stan", "--json", "--root", str(traced), *junit_arg(traced)]) == 0
    (change,) = json.loads(capsys.readouterr().out)["changes"]
    coverage = {s["id"]: [t["result"] for t in s["tests"]] for s in change["scenarios"]}
    assert coverage == {"AUTH-002.1": ["failed"], "AUTH-002.2": []}
