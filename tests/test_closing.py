"""Closing a change: U7 main spec only from an accepted archived change, U5 on the archive, built = to be closed,
the review note, and a requirement without a scenario (U1)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from conftest import OWNER, commit, git, python_test, requirement, spec, write_file

from maszynownia.cli import main

CHANGE = "openspec/changes/logout/"
ARCHIVED = "openspec/changes/archive/2026-12-17-logout/"
MAIN = "openspec/specs/auth/spec.md"
LOGIN = requirement("AUTH-001", "Login", "AUTH-001.1 Good password")
LOGOUT = requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")
EVIDENCE = "1582896817035550832: „accepted”, 2026-12-17"
PROPOSAL = "# Logout\n\n**Klasa**: Z2\n\nAutorka: anthropic/claude-opus-5-5\n" + OWNER
REVIEW = "- 2026-12-17 google/gemini-4: no P1/P2\n"
# What changes archived before ADR 0019 have instead of recenzja.md.
FORMER_VERDICTS = (
    "# Verdicts\n\n| Zadanie | Werdykt | Commit | Kto |\n| --- | --- | --- | --- |\n"
    "| 1.1 | ZGODNE | abc1234 | weryfikatorka-zgodnosci |\n| recenzja | brak P1/P2 | abc1234 | recenzentka-jakosci |\n"
)


def check(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> list[tuple[str, str, str]]:
    code = main(["check", "--json", "--local", "--root", str(root), *args])
    payload = json.loads(capsys.readouterr().out)
    found = [(rule["code"], f["path"], f["status"]) for rule in payload["rules"] for f in rule["findings"]]
    assert (code == 0) == (not found)
    return found


def accept(root: Path, capsys: pytest.CaptureFixture[str], stage: str) -> None:
    assert (
        main(["akceptuj", "logout", "--etap", stage, "--kto", "Owner", "--dowod", EVIDENCE, "--root", str(root)]) == 0
    )
    capsys.readouterr()


@pytest.fixture
def managed(repo: Path) -> Path:
    """A repo under the rules (config in the base) with one main requirement."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, MAIN, spec(LOGIN))
    write_file(repo, "tests/test_login.py", python_test("test_login", "AUTH-001.1"))
    commit(repo)
    return repo


@pytest.fixture
def built(managed: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    """An accepted change with every task ticked, committed, not archived yet."""
    write_file(managed, CHANGE + "proposal.md", PROPOSAL)
    write_file(managed, CHANGE + "specs/auth/spec.md", "## ADDED Requirements\n\n" + LOGOUT)
    write_file(managed, CHANGE + "tasks.md", "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n")
    accept(managed, capsys, "spec")
    accept(managed, capsys, "plan")
    write_file(managed, CHANGE + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n")
    write_file(managed, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    commit(managed)
    return managed


def archive(root: Path, review: str | None = REVIEW) -> None:
    """What `openspec archive` does: move the change and apply its delta to the main spec."""
    if review is not None:
        write_file(root, CHANGE + "recenzja.md", review)
    (root / ARCHIVED).parent.mkdir(parents=True, exist_ok=True)
    shutil.move(root / CHANGE, root / ARCHIVED)
    write_file(root, MAIN, spec(LOGIN, LOGOUT))


def test_u1_requirement_without_scenario(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a requirement with no scenario passes, so nothing can ever test it (OpenSpec rejects it)."""
    write_file(managed, CHANGE + "specs/auth/spec.md", "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout"))
    assert check(managed, capsys, "--base", "HEAD") == [("U1", CHANGE + "specs/auth/spec.md", "ERROR")]


def test_archive_without_tasks_needs_only_the_spec_acceptance(
    managed: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a change without tasks.md is blocked for a missing plan, or its unaccepted spec reaches the main one."""
    base = git(managed, "rev-parse", "HEAD")
    write_file(managed, CHANGE + "proposal.md", PROPOSAL)
    write_file(managed, CHANGE + "specs/auth/spec.md", "## ADDED Requirements\n\n" + LOGOUT)
    accept(managed, capsys, "spec")
    write_file(managed, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    archive(managed, review=None)
    assert check(managed, capsys, "--base", base) == []
    (managed / ARCHIVED / "akceptacja.yaml").unlink()
    assert ("U5", ARCHIVED, "ERROR") in check(managed, capsys, "--base", base)


@pytest.mark.parametrize(
    ("delta", "code"),
    [
        ("## ADDED Requirements\n\n" + LOGOUT, "src/app.py"),
        ("## MODIFIED Requirements\n\n" + LOGIN, None),
        ("## REMOVED Requirements\n\n### Requirement: Login\n", None),
    ],
)
def test_u5_archive_without_tasks_cannot_skip_the_plan(
    managed: Path, capsys: pytest.CaptureFixture[str], delta: str, code: str | None
) -> None:
    """Defect: a change that builds code, or changes behaviour, is archived without tasks.md and no plan acceptance."""
    base = git(managed, "rev-parse", "HEAD")
    write_file(managed, CHANGE + "proposal.md", PROPOSAL)
    write_file(managed, CHANGE + "specs/auth/spec.md", delta)
    accept(managed, capsys, "spec")
    if code:
        write_file(managed, code, "x = 1\n")
    archive(managed, review=None)
    assert ("U5", ARCHIVED, "ERROR") in check(managed, capsys, "--base", base)
    commit(managed)
    assert ("U5", ARCHIVED, "ERROR") not in check(managed, capsys, "--base", "HEAD")  # an old archive stays green


def u7(found: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    return [finding for finding in found if finding[0] == "U7"]


def test_u7_main_spec_edited_without_a_change(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the main spec is rewritten or extended directly, with no delta and no acceptance."""
    base = git(managed, "rev-parse", "HEAD")
    write_file(managed, MAIN, spec(LOGIN.replace("MUST", "MUST NOT")))
    assert u7(check(managed, capsys, "--base", base)) == [("U7", MAIN, "ERROR")]
    write_file(managed, MAIN, spec(LOGIN, LOGOUT))
    assert u7(check(managed, capsys, "--base", base)) == [("U7", MAIN, "ERROR")]
    write_file(managed, MAIN, spec())
    assert u7(check(managed, capsys, "--base", base)) == [("U7", MAIN, "ERROR")]


def test_u7_without_base_is_unmeasured(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: without --base nobody checks where the main spec came from, and the run still looks green."""
    assert check(managed, capsys) == [("U7", "openspec/specs/", "UNMEASURED")]


def test_closed_change_passes_and_feeds_the_main_spec(built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a properly accepted, built, verified and archived change is red, so closing cannot be done."""
    base = git(built, "rev-parse", "HEAD")
    archive(built)
    assert check(built, capsys, "--base", base) == []


def test_u5_change_created_in_the_archive(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change written straight into the archive skips both acceptances and still feeds the main spec."""
    base = git(managed, "rev-parse", "HEAD")
    write_file(managed, ARCHIVED + "proposal.md", "# Logout\n")
    write_file(managed, ARCHIVED + "specs/auth/spec.md", "## ADDED Requirements\n\n" + LOGOUT)
    write_file(managed, ARCHIVED + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n")
    write_file(managed, ARCHIVED + "recenzja.md", REVIEW)
    write_file(managed, MAIN, spec(LOGIN, LOGOUT))
    write_file(managed, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    found = check(managed, capsys, "--base", base)
    assert ("U5", ARCHIVED, "ERROR") in found
    assert ("U7", MAIN, "ERROR") in found


def test_u5_archived_change_edited_after_acceptance(built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the delta is changed while archiving, so the main spec gets text nobody accepted."""
    base = git(built, "rev-parse", "HEAD")
    archive(built)
    write_file(built, ARCHIVED + "proposal.md", "# Logout, widened\n")
    assert check(built, capsys, "--base", base) == [("U5", ARCHIVED + "proposal.md", "ERROR")]


def test_u6_built_change_must_be_closed(built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change with every task done is merged and left open forever, its spec never reaches the main spec."""
    assert check(built, capsys, "--base", "HEAD") == [("U6", CHANGE + "tasks.md", "ERROR")]


def test_u6_archive_needs_a_review_note(built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change is closed with no note of the review (none, empty, headings only)."""
    base = git(built, "rev-parse", "HEAD")
    archive(built, review=None)
    missing = [("U6", ARCHIVED + "recenzja.md", "ERROR")]
    assert check(built, capsys, "--base", base) == missing
    for name in ("recenzja.md", "werdykty.md"):
        for empty in ("", "\n \n", "\ufeff# Recenzja\n\n## Wynik\n"):
            write_file(built, ARCHIVED + name, empty)
            assert check(built, capsys, "--base", base) == missing, (name, empty)
        (built / ARCHIVED / name).unlink()


def test_u6_former_verdict_table_counts_as_the_review_note(built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change archived before ADR 0019, with werdykty.md and no recenzja.md, turns red."""
    base = git(built, "rev-parse", "HEAD")
    archive(built, review=None)
    write_file(built, ARCHIVED + "werdykty.md", FORMER_VERDICTS)
    assert check(built, capsys, "--base", base) == []


def test_stan_marks_a_built_change(built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a built change looks like one still being built, so nobody sees that it waits for closing."""
    assert main(["stan", "--json", "--root", str(built)]) == 0
    (change,) = json.loads(capsys.readouterr().out)["changes"]
    assert (change["stage"], change["built"]) == ("plan_accepted", True)
    assert main(["stan", "--root", str(built)]) == 0
    assert "logout: built" in capsys.readouterr().out
