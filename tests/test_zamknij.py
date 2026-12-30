"""`masz zamknij` (ADR 0019): the delta reaches the main spec and the change is archived, or nothing is written.

And U7: the main spec says what the archived delta says.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import OWNER, commit, git, python_test, requirement, spec, write_file
from process import CHANGE, run

from maszynownia.trace.merge import MergeError, merge

MAIN = "openspec/specs/auth/spec.md"
LOGIN = requirement("AUTH-001", "Login", "AUTH-001.1 Good password")
RESET = requirement("AUTH-002", "Reset", "AUTH-002.1 Link is sent")
LOGOUT = requirement("AUTH-003", "Logout", "AUTH-003.1 Session ends")
STRICT = LOGIN.replace("MUST do Login", "MUST do Login twice")
PROPOSAL = (
    "# Change\n\n**Klasa**: Z2\n\nAutorka: anthropic/claude-opus-5-5\n\nSee [notes](../../../docs/howto/x.md).\n"
    + OWNER
)
SMALL = PROPOSAL.replace("**Klasa**", "**Tryb**: ma\u0142a\n\n**Klasa**")
ADDED = "## ADDED Requirements\n\n" + LOGOUT
MODIFIED = "## MODIFIED Requirements\n\n" + STRICT
REMOVED = "## REMOVED Requirements\n\n### Requirement: Reset\n\n**Reason**: unused\n"
BILLING = "## ADDED Requirements\n\n" + requirement("BILL-001", "Invoice", "BILL-001.1 Sent")
REVIEW = ("--recenzja", "google/gemini-4: znaleziono: nic; sprawdzono: the whole diff")


def today() -> str:
    return datetime.now(UTC).date().isoformat()


def archived() -> str:
    return f"openspec/changes/archive/{today()}-logout/"


@pytest.fixture
def managed(repo: Path) -> Path:
    """A repo under the rules with two tested requirements and a document the change links to."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, "docs/howto/x.md", "# Notes\n")
    write_file(repo, MAIN, spec(LOGIN, RESET))
    write_file(repo, "tests/test_login.py", python_test("test_login", "AUTH-001.1"))
    write_file(repo, "tests/test_reset.py", python_test("test_reset", "AUTH-002.1"))
    commit(repo)
    return repo


def build(
    root: Path,
    capsys: pytest.CaptureFixture[str],
    delta: str,
    sid: str | None,
    proposal: str = PROPOSAL,
) -> str:
    """An accepted, built and committed change `logout`; returns the revision before it."""
    base = git(root, "rev-parse", "HEAD")
    capability = "billing" if "BILL-" in delta else "auth"
    write_file(root, CHANGE + "proposal.md", proposal)
    write_file(root, CHANGE + f"specs/{capability}/spec.md", delta)
    task = f"- [ ] 1.1 Build ({sid})\n" if sid else "- [ ] 1.1 Build\n"
    write_file(root, CHANGE + "tasks.md", task)
    stages: list[tuple[str, ...]] = [()] if proposal == SMALL else [("--etap", "spec"), ("--etap", "plan")]
    for stage in stages:
        code, out = run(root, capsys, "akceptuj", "logout", "--kto", "Owner", "--dowod", "ok", *stage)
        assert code == 0, out
    write_file(root, CHANGE + "tasks.md", task.replace("[ ]", "[x]"))
    if sid:
        write_file(root, "tests/test_new.py", python_test("test_new", sid))
    commit(root)
    return base


def blocks(text: str) -> str:
    """The text without the number of blank lines between its blocks."""
    return re.sub("\n{2,}", "\n\n", text).rstrip()


def check(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> str:
    code, out = run(root, capsys, "check", "--local", "--base", base)
    assert (code == 0) == (" 0 errors, 0 unmeasured" in out), out
    return "" if code == 0 else out


@pytest.mark.parametrize("proposal", [PROPOSAL, SMALL])
@pytest.mark.parametrize(
    "case",
    [
        (ADDED, "AUTH-003.1", spec(LOGIN, RESET, LOGOUT)),
        (MODIFIED, "AUTH-001.1", spec(STRICT, RESET)),
        (REMOVED, None, spec(LOGIN)),
        (REMOVED + "\n" + ADDED, "AUTH-003.1", spec(LOGIN, LOGOUT)),
    ],
)
def test_closed_change_is_applied_and_green(
    managed: Path, capsys: pytest.CaptureFixture[str], proposal: str, case: tuple[str, str | None, str]
) -> None:
    """Defect: closing applies the delta wrongly, breaks the acceptance or a link, or leaves the change red."""
    delta, sid, expected = case
    if "REMOVED" in delta:
        proposal = PROPOSAL  # a small change cannot remove
    base = build(managed, capsys, delta, sid, proposal=proposal)
    if "REMOVED" in delta:
        (managed / "tests/test_reset.py").unlink()
        commit(managed)
    head = git(managed, "rev-parse", "HEAD")
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW)
    assert code == 0, out
    assert git(managed, "rev-parse", "HEAD") == head
    assert not (managed / CHANGE).exists()
    assert blocks((managed / MAIN).read_text(encoding="utf-8")) == blocks(expected)
    note = (managed / archived() / "recenzja.md").read_text(encoding="utf-8")
    assert f"- {today()} {REVIEW[1]}\n" in note
    assert "[notes](../../../../docs/howto/x.md)" in (managed / archived() / "proposal.md").read_text(encoding="utf-8")
    assert check(managed, capsys, base) == ""


def test_new_capability_gets_its_purpose_and_links(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a new capability has no purpose, or a link of its block breaks on the way to the main spec."""
    link = "[notes](../../../../../docs/howto/x.md) and [design](../../design.md#a)"
    delta = BILLING.replace("MUST do Invoice.", f"MUST do Invoice, see {link}.")
    write_file(managed, CHANGE + "design.md", "# A\n")
    base = build(managed, capsys, delta, "BILL-001.1")
    write_file(managed, "docs/howto/link.md", "# L\n\n[old](../../openspec/changes/logout/design.md)\n")
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW)
    assert code == 1
    assert "--cel" in out
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW, "--cel", "billing: Invoices: sent once.")
    assert code == 0, out
    assert "still points at openspec/changes/logout/ (not changed): docs/howto/link.md" in out
    main = (managed / "openspec/specs/billing/spec.md").read_text(encoding="utf-8")
    assert main.startswith("# billing Specification\n\n## Purpose\n\nInvoices: sent once.\n\n## Requirements\n\n###")
    assert f"[design](../../changes/archive/{today()}-logout/design.md#a)" in main
    assert "[notes](../../../docs/howto/x.md)" in main
    assert check(managed, capsys, base) == ""


def untick(root: Path) -> None:
    write_file(root, CHANGE + "tasks.md", "- [ ] 1.1 Build (AUTH-003.1)\n")


def edit_after_acceptance(root: Path) -> None:
    write_file(root, CHANGE + "proposal.md", PROPOSAL + "More.\n")


def drop_acceptance(root: Path) -> None:
    (root / CHANGE / "akceptacja.yaml").unlink()


def drop_test(root: Path) -> None:
    (root / "tests/test_new.py").unlink()


def occupy_target(root: Path) -> None:
    write_file(root, archived() + "proposal.md", "# Old\n")


def stale_main(root: Path) -> None:
    write_file(root, MAIN, spec(LOGIN, RESET, LOGOUT))


@pytest.mark.parametrize(
    ("spoil", "why"),
    [
        (untick, "not ticked"),
        (edit_after_acceptance, "not current"),
        (drop_acceptance, "no `spec` and `plan` acceptance"),
        (drop_test, "has no test"),
        (occupy_target, "already exists"),
        (stale_main, "already in the main spec"),
    ],
)
def test_refusal_writes_nothing(
    managed: Path, capsys: pytest.CaptureFixture[str], spoil: Callable[[Path], None], why: str
) -> None:
    """Defect: a change that is not ready is archived, or a refusal leaves half of the change behind."""
    build(managed, capsys, ADDED, "AUTH-003.1")
    spoil(managed)
    commit(managed)
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW)
    assert code == 1
    assert why in out
    assert git(managed, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    ("args", "why"),
    [
        (("logout", "--recenzja", " "), "--recenzja"),
        (("../changes/logout", *REVIEW), "no active change"),
        (("logout..", *REVIEW), "no active change"),
        (("logout", *REVIEW, "--cel", "auth: x"), "--cel is only for a new one"),
        (("logout", *REVIEW, "--cel", "other: x"), "no delta in this change"),
    ],
)
def test_refused_arguments_write_nothing(
    managed: Path, capsys: pytest.CaptureFixture[str], args: tuple[str, ...], why: str
) -> None:
    """Defect: an empty review note, a path for a change ID or a wrong --cel is taken and something is written."""
    build(managed, capsys, ADDED, "AUTH-003.1")
    code, out = run(managed, capsys, "zamknij", *args)
    assert code == 1
    assert why in out
    assert git(managed, "status", "--porcelain") == ""


def link_directory(link: Path, target: Path) -> None:
    """A junction on Windows (needs no rights), a symlink elsewhere."""
    if sys.platform == "win32":
        shell = shutil.which("cmd")
        assert shell is not None
        subprocess.run([shell, "/c", "mklink", "/J", str(link), str(target)], capture_output=True, check=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def test_linked_directory_is_refused(
    managed: Path, capsys: pytest.CaptureFixture[str], tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Defect: a link inside the change leads the rewriting of files out of the repository."""
    build(managed, capsys, ADDED, "AUTH-003.1")
    outside = tmp_path_factory.mktemp("outside")
    write_file(outside, "secret.md", "[a](../../../docs/howto/x.md)\n")
    link_directory(managed / CHANGE / "extra", outside)
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW)
    assert code == 1
    assert "link" in out
    assert (outside / "secret.md").read_text(encoding="utf-8") == "[a](../../../docs/howto/x.md)\n"
    assert not (managed / archived()).exists()


@pytest.mark.parametrize(
    "delta",
    [
        "## RENAMED Requirements\n\n- FROM: `### Requirement: Login`\n- TO: `### Requirement: Sign in`\n",
        ADDED + "### requirement: Lost\n\nText.\n",
        ADDED + "## Added Requirements\n\n" + RESET,
        "## REMOVED Requirements\n\n- Reset\n",
        "<!--\n" + ADDED + "-->\n",
        MODIFIED.replace("**ID**: AUTH-001\n\n", ""),
        "## MODIFIED Requirements\n\n" + LOGOUT,
        "## REMOVED Requirements\n\n### Requirement: Gone\n",
    ],
)
def test_merge_refuses_what_it_cannot_apply(delta: str) -> None:
    """Defect: a part of a delta is dropped or guessed without a word, and the main spec loses a requirement."""
    with pytest.raises(MergeError):
        merge(spec(LOGIN, RESET), delta, None)


def test_merge_keeps_every_other_byte() -> None:
    """Defect: closing rewrites line endings or text around the requirement it changes."""
    main = spec(LOGIN, RESET) + "## Notes\n\nKept  \n\n\nlast line without end"
    main = main.replace("\n", "\r\n")
    old, new = LOGIN.rstrip().replace("\n", "\r\n"), STRICT.rstrip().replace("\n", "\r\n")
    assert merge(main, MODIFIED, None) == main.replace(old, new)
    added = LOGOUT.rstrip().replace("\n", "\r\n")
    assert merge(main, ADDED, None) == main.replace("## Notes", f"{added}\r\n\r\n## Notes")
    assert merge(main, REMOVED, None) == main.replace(RESET.replace("\n", "\r\n") + "", "")


def test_u7_compares_the_text_of_new_archives(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the main spec gets another sentence than the accepted delta, and only the ID is compared."""
    base = build(managed, capsys, MODIFIED, "AUTH-001.1")
    assert run(managed, capsys, "zamknij", "logout", *REVIEW)[0] == 0
    write_file(managed, MAIN, spec(STRICT.replace("twice", "never"), RESET))
    assert f"U7 {MAIN}: AUTH-001 is missing or differs" in check(managed, capsys, base)
    write_file(managed, MAIN, spec(LOGIN, RESET))
    assert f"U7 {MAIN}: AUTH-001 is missing or differs" in check(managed, capsys, base)
    commit(managed)
    assert check(managed, capsys, "HEAD") == ""  # an old archive is not compared again


def test_u7_removal_that_was_not_done(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change is archived as a removal and the requirement stays in the main spec."""
    base = build(managed, capsys, REMOVED, None)
    assert run(managed, capsys, "zamknij", "logout", *REVIEW)[0] == 0
    write_file(managed, MAIN, spec(LOGIN, RESET))
    assert f"U7 {MAIN}: Reset is still there" in check(managed, capsys, base)


def test_u7_another_relative_link_is_green(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a block copied by `openspec archive`, or with links rewritten for its new place, turns red."""
    linked = STRICT.replace("twice.", "twice, see [n](../../../../../docs/howto/x.md).")
    base = build(managed, capsys, "## MODIFIED Requirements\n\n" + linked, "AUTH-001.1")
    assert run(managed, capsys, "zamknij", "logout", *REVIEW)[0] == 0
    closed = (managed / MAIN).read_text(encoding="utf-8")
    assert "[n](../../../docs/howto/x.md)" in closed
    assert "U7" not in check(managed, capsys, base)
    write_file(managed, MAIN, closed.replace("../../../docs/howto", "../../../../../../docs/howto"))
    assert "U7" not in check(managed, capsys, base)  # as `openspec archive` leaves it: the delta copied
    write_file(managed, MAIN, closed.replace("howto/x.md", "README.md"))
    assert "U7" in check(managed, capsys, base)


def test_u7_last_archive_wins(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: two changes of one diff touch one requirement and the older text is demanded too."""
    base = build(managed, capsys, MODIFIED, "AUTH-001.1")
    assert run(managed, capsys, "zamknij", "logout", *REVIEW)[0] == 0
    older = "openspec/changes/archive/2020-01-01-first/"
    write_file(managed, older + "specs/auth/spec.md", MODIFIED.replace("twice", "once"))
    assert "AUTH-001 is missing" not in check(managed, capsys, base)
    write_file(managed, older + "specs/auth/spec.md", "## REMOVED Requirements\n\n### Requirement: Login\n")
    assert "is still there" not in check(managed, capsys, base)


def test_failed_write_is_undone(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the directory of a new capability cannot be made, and the change stays archived but not applied."""
    write_file(managed, "openspec/specs/billing", "a file where the capability goes\n")
    build(managed, capsys, BILLING, "BILL-001.1")
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW, "--cel", "billing: Invoices.")
    assert code == 1
    assert "cannot write" in out
    assert "NOT put back" not in out
    assert (managed / CHANGE / "akceptacja.yaml").exists()
    assert not (managed / archived()).exists()
    assert git(managed, "status", "--porcelain") == ""


def accept_both(root: Path, capsys: pytest.CaptureFixture[str], change: str) -> None:
    for stage in ("spec", "plan"):
        args = ("akceptuj", change, "--etap", stage, "--kto", "Owner", "--dowod", "ok")
        code, out = run(root, capsys, *args)
        assert code == 0, out


@pytest.mark.parametrize("delta", [MODIFIED, "## REMOVED Requirements\n\n### Requirement: Login\n"])
def test_older_delta_does_not_undo_a_newer_one(managed: Path, capsys: pytest.CaptureFixture[str], delta: str) -> None:
    """Defect: change A, accepted before B was closed, is closed after it and B's sentence silently disappears."""
    build(managed, capsys, delta, "AUTH-001.1" if "MODIFIED" in delta else None)
    other = "openspec/changes/second/"
    write_file(managed, other + "proposal.md", PROPOSAL)
    write_file(managed, other + "specs/auth/spec.md", MODIFIED.replace("twice", "thrice"))
    write_file(managed, other + "tasks.md", "- [ ] 1.1 Build (AUTH-001.1)\n")
    accept_both(managed, capsys, "second")
    write_file(managed, other + "tasks.md", "- [x] 1.1 Build (AUTH-001.1)\n")
    commit(managed)
    assert run(managed, capsys, "zamknij", "second", *REVIEW)[0] == 0
    commit(managed)
    code, out = run(managed, capsys, "zamknij", "logout", *REVIEW)
    assert code == 1
    assert "changed after the acceptance" in out
    assert git(managed, "status", "--porcelain") == ""
    if "MODIFIED" not in delta:
        return
    write_file(managed, CHANGE + "specs/auth/spec.md", MODIFIED.replace("twice", "thrice and twice"))
    accept_both(managed, capsys, "logout")  # not committed yet: compared with HEAD
    assert run(managed, capsys, "zamknij", "logout", *REVIEW)[0] == 0
    assert "thrice and twice" in (managed / MAIN).read_text(encoding="utf-8")


def test_shallow_clone_cannot_close(
    managed: Path, capsys: pytest.CaptureFixture[str], tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Defect: without the history nobody knows what the spec said at acceptance, and the change closes anyway."""
    build(managed, capsys, MODIFIED, "AUTH-001.1")
    clone = tmp_path_factory.mktemp("shallow") / "repo"
    git(managed, "clone", "-q", "--depth", "1", managed.as_uri(), str(clone))
    code, out = run(clone, capsys, "zamknij", "logout", *REVIEW)
    assert code == 1
    assert "shallow clone" in out
    assert git(clone, "status", "--porcelain") == ""


def test_u7_removal_hidden_by_the_replacement(managed: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: REMOVED by name and ADDED under that name with a new ID leaves the old block, and U7 is green."""
    replacement = RESET.replace("AUTH-002", "AUTH-003")
    base = build(managed, capsys, REMOVED + "\n## ADDED Requirements\n\n" + replacement, "AUTH-003.1")
    (managed / "tests/test_reset.py").unlink()
    commit(managed)
    assert run(managed, capsys, "zamknij", "logout", *REVIEW)[0] == 0
    assert "U7" not in check(managed, capsys, base)
    write_file(managed, MAIN, spec(LOGIN, RESET, replacement))
    assert f"U7 {MAIN}: Reset is still there" in check(managed, capsys, base)
