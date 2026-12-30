"""ADR 0020: the owner is asked before the build, sees the look early, and the review note says what was found."""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import python_test, requirement, write_file
from process import CHANGE, accept, make_change, run

from maszynownia.trace.owner import review_problem

ASKED = "**W\u0142a\u015bciciel**: zapytano 2026-12-30: printer or laser? - printer"
PREVIEW = "**Podgl\u0105d**: po zadaniu 1.1"
NO_PREVIEW = "**Podgl\u0105d**: nie dotyczy: no page"
SPLIT = "**Podzia\u0142**"
HEAD = "# Logout\n\n**Klasa**: Z2\n\n"
REVIEW = "google/gemini-4: znaleziono: a dead test; poprawiono: the test"


@pytest.fixture
def change(repo: Path) -> Path:
    return make_change(repo)


def propose(root: Path, *lines: str) -> None:
    write_file(root, CHANGE + "proposal.md", HEAD + "\n\n".join(lines) + "\n")


@pytest.mark.parametrize(
    ("lines", "why"),
    [
        ((NO_PREVIEW,), "ciciel**: ...`"),
        ((ASKED, ASKED, NO_PREVIEW), "ciciel**: ...`"),
        (("**W\u0142a\u015bciciel**: bez pyta\u0144", NO_PREVIEW), "ciciel**: ...`"),
        (("**W\u0142a\u015bciciel**: bez pyta\u0144: <gdzie brief to rozstrzyga>", NO_PREVIEW), "ciciel**: ...`"),
        (("<!--", ASKED, "-->", NO_PREVIEW), "ciciel**: ...`"),
        ((ASKED,), "d**: ...`"),
        ((ASKED, "**Podgl\u0105d**: po zadaniu 3.2"), "d**: ...`"),
    ],
)
def test_spec_without_the_owner_lines_is_refused(
    change: Path, capsys: pytest.CaptureFixture[str], lines: tuple[str, ...], why: str
) -> None:
    """Defect: a change is built on an assumption nobody asked the owner about, or its look is shown at the very end."""
    propose(change, *lines)
    code, out = accept(change, capsys, "Owner")
    assert code == 1
    assert why in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_preview_task_must_be_in_the_plan(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the preview is promised after a task that the plan does not have, so nobody shows it."""
    propose(change, ASKED, PREVIEW)
    assert accept(change, capsys, "Owner")[0] == 0
    write_file(change, CHANGE + "tasks.md", "- [ ] 1.10 Logout (AUTH-002.1)\n")
    code, out = accept(change, capsys, "Owner", stage="plan")
    assert code == 1
    assert "after task 1.1 " in out
    write_file(change, CHANGE + "tasks.md", "- [ ] 1.1 Logout (AUTH-002.1)\n")
    assert accept(change, capsys, "Owner", stage="plan")[0] == 0


@pytest.mark.parametrize(("count", "reason", "code"), [(30, "", 0), (31, "", 1), (31, "one format, no use alone", 0)])
def test_big_change_is_split_or_says_why(
    change: Path, capsys: pytest.CaptureFixture[str], count: int, reason: str, code: int
) -> None:
    """Defect: a whole release goes as one change, so its manual checks wait until the end."""
    titles = [f"AUTH-002.{n} Case {n}" for n in range(1, count + 1)]
    write_file(
        change, CHANGE + "specs/auth/spec.md", "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", *titles)
    )
    propose(change, ASKED, NO_PREVIEW, f"{SPLIT}: {reason}")
    assert accept(change, capsys, "Owner")[0] == code


def test_closing_needs_findings_and_the_owner_who_saw_it(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the archive says only that the review passed, or a change closes though the owner never saw it."""
    propose(change, ASKED, PREVIEW)
    assert accept(change, capsys, "Owner")[0] == 0
    assert accept(change, capsys, "Owner", stage="plan")[0] == 0
    write_file(change, CHANGE + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n")
    write_file(change, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    for note in (
        "google/gemini-4: accepted",
        "google/gemini-4: znaleziono: nic",
        "google/gemini-4: znaleziono: nic; poprawiono: nic",
        "znaleziono: x; poprawiono: y",
        "<dostawca/model>: znaleziono: <co>; poprawiono: <co>",
    ):
        code, out = run(change, capsys, "zamknij", "logout", "--recenzja", note, "--podglad", "2026-12-30: ok")
        assert (code, "--recenzja is" in out) == (1, True), note
    for shown in ("", "seen", "<data>: <co>"):
        code, out = run(change, capsys, "zamknij", "logout", "--recenzja", REVIEW, "--podglad", shown)
        assert (code, "--podglad" in out) == (1, True), shown
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", REVIEW, "--podglad", "2026-12-30: ok")
    assert code == 0, out
    today = datetime.now(UTC).date().isoformat()
    note = (change / f"openspec/changes/archive/{today}-logout/recenzja.md").read_text(encoding="utf-8")
    assert f"- {today} {REVIEW}\n- {today} **Podgl\u0105d**: 2026-12-30: ok\n" in note


@pytest.mark.parametrize(
    "note",
    [
        "a/b: znaleziono: brak testu dla X; poprawiono: dodany",
        "ollama/qwen3:32b: znaleziono: nic w kodzie, blad w README; poprawiono: README",
        "a/b: znaleziono: nic; sprawdzono: caly diff",
    ],
)
def test_real_review_notes_pass(note: str) -> None:
    """Defect: a finding that starts with a common word, or a model name with a colon, is refused."""
    assert review_problem(note) is None


def test_values_as_people_write_them(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: backticks from the template, a comparison, a tag or a bold task number refuse a complete proposal."""
    asked = ASKED.replace("printer or laser? - printer", "<5 s or >10 s, <video>? - <5 s")
    propose(change, asked + " <!-- chat -->", "**Podgl\u0105d**: `po zadaniu 1.1`")
    assert accept(change, capsys, "Owner")[0] == 0
    write_file(change, CHANGE + "tasks.md", "- [ ] **1.1** Logout (AUTH-002.1)\n")
    assert accept(change, capsys, "Owner", stage="plan")[0] == 0


def test_change_accepted_before_the_rule_still_closes(
    change: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Defect: changes accepted before ADR 0020 have no owner lines and can no longer be closed."""
    propose(change, "Why.")
    with monkeypatch.context() as former:
        former.setattr(sys.modules["maszynownia.trace.accept"], "spec_problems", lambda repo, name: [])
        assert accept(change, capsys, "Owner")[0] == 0
        assert accept(change, capsys, "Owner", stage="plan")[0] == 0
    write_file(change, CHANGE + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n")
    write_file(change, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", REVIEW)
    assert code == 0, out
