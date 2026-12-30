"""U5 acceptance, `masz akceptuj` and the U0 baseline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import OWNER, commit, git, python_test, requirement, spec, write_file

from maszynownia.cli import main

CHANGE = "openspec/changes/logout/"
DELTA = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")


def run(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main([*args, "--root", str(root)])
    out = capsys.readouterr()
    return code, out.out + out.err


def findings(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> list[tuple[str, str, str]]:
    code, out = run(root, capsys, "check", "--json", *args)
    payload = json.loads(out)
    assert (code == 0) == payload["ok"]
    return [(rule["code"], f["path"], f["status"]) for rule in payload["rules"] for f in rule["findings"]]


@pytest.fixture
def change(repo: Path) -> Path:
    """A change with proposal, delta, design and tasks, committed (nothing accepted yet)."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z2\n" + OWNER)
    write_file(repo, CHANGE + "stan.md", "# Stan\n\nAutorka: `anthropic/claude-opus-5-5`\n")
    write_file(repo, CHANGE + "specs/auth/spec.md", DELTA)
    write_file(repo, CHANGE + "design.md", "# Design\n")
    write_file(repo, CHANGE + "tasks.md", "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n- [ ] 1.2 Docs\n")
    commit(repo)
    return repo


EVIDENCE = "1582896817035550832: „accepted”, 2026-12-14"


def accept(
    root: Path, capsys: pytest.CaptureFixture[str], stage: str, evidence: str = EVIDENCE, kto: str = "Owner"
) -> tuple[int, str]:
    return run(root, capsys, "akceptuj", "logout", "--etap", stage, "--kto", kto, "--dowod", evidence)


def test_withdrawn_acceptance_no_longer_counts(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `--wycofaj` leaves the entry, or drops the other stage too, so a returned plan still allows code."""
    file = change / CHANGE / "akceptacja.yaml"
    assert accept(change, capsys, "spec")[0] == 0
    assert accept(change, capsys, "plan")[0] == 0
    assert run(change, capsys, "akceptuj", "logout", "--etap", "plan", "--wycofaj")[0] == 0
    assert "spec:" in file.read_text(encoding="utf-8")
    assert "plan:" not in file.read_text(encoding="utf-8")
    assert run(change, capsys, "akceptuj", "logout", "--etap", "spec", "--wycofaj")[0] == 0
    assert not file.exists()


def test_accepted_change_with_code_passes(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a properly accepted change is still red, so the acceptance flow cannot be followed at all."""
    base = git(change, "rev-parse", "HEAD")
    assert accept(change, capsys, "spec")[0] == 0
    assert accept(change, capsys, "plan")[0] == 0
    write_file(change, "src/app.py", "x = 1\n")
    write_file(change, CHANGE + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n- [ ] 1.2 Docs\n")  # progress
    write_file(change, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))  # ticked = tested (U6)
    assert findings(change, capsys, "--base", base) == []


def test_u5_code_without_plan_acceptance(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: code is built for a change whose plan nobody accepted."""
    base = git(change, "rev-parse", "HEAD")
    assert accept(change, capsys, "spec")[0] == 0
    write_file(change, "src/app.py", "x = 1\n")
    assert findings(change, capsys, "--base", base) == [("U5", CHANGE, "ERROR")]


def test_u5_ignores_code_merged_to_target_after_fork(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: code that landed on the target branch after the fork is blamed on a spec-only change branch."""
    assert accept(change, capsys, "spec")[0] == 0
    commit(change)
    git(change, "checkout", "-q", "-b", "feature")
    git(change, "checkout", "-q", "master")
    write_file(change, "src/other.py", "y = 2\n")
    target = commit(change)
    git(change, "checkout", "-q", "feature")
    write_file(change, CHANGE + "stan.md", "# Stan\n")
    commit(change)
    assert findings(change, capsys, "--base", target) == []


def test_u5_spec_edited_after_acceptance(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the delta is silently changed after the human accepted it."""
    assert accept(change, capsys, "spec")[0] == 0
    write_file(change, CHANGE + "specs/auth/spec.md", DELTA.replace("MUST", "MUST quietly"))
    base = commit(change)
    assert findings(change, capsys, "--base", base) == [("U5", CHANGE + "specs/auth/spec.md", "ERROR")]


def test_u5_without_base_is_unmeasured(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: with no --base the code check cannot run and the change silently passes."""
    assert findings(change, capsys) == [("U5", "openspec/changes/", "UNMEASURED")]


def test_plan_acceptance_needs_accepted_spec(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a plan is accepted on top of a spec nobody accepted."""
    code, out = accept(change, capsys, "plan")
    assert code == 1
    assert "not accepted yet" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def u0(found: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    return [finding for finding in found if finding[0] == "U0"]


def test_u0_baseline_hides_debt_but_cannot_grow(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the baseline accepts new debt (it must only shrink) or keeps entries that are already fixed."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("AUTH-001", "Login", "AUTH-001.1 Good")))
    assert run(repo, capsys, "baseline", "--write")[0] == 0
    base = commit(repo)
    assert findings(repo, capsys, "--base", base) == []
    write_file(
        repo, "openspec/specs/auth/spec.md", spec(requirement("AUTH-001", "Login", "AUTH-001.1 Good", "AUTH-001.2 Bad"))
    )
    assert run(repo, capsys, "baseline", "--write")[0] == 0
    assert u0(findings(repo, capsys, "--base", base)) == [("U0", ".masz/baseline.json", "ERROR")]
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("AUTH-001", "Login")))
    assert ("U0", ".masz/baseline.json", "ERROR") in findings(repo, capsys, "--base", base)


@pytest.mark.parametrize(
    ("author", "reviewer"),
    [
        ("`anthropic/claude-opus-5-5`", "anthropic/claude-opus-5-5"),
        ("`anthropic/claude-opus-5-5`", "claude-opus-5-5"),
        ("claude-opus-5-5", "anthropic/claude-opus-5-5"),
        ("Anthropic/Claude-Opus-5-5", "`CLAUDE-OPUS-5-5`"),
        ("anthropic/claude-opus-5-5", "anthropic/claude-opus-5.5"),
        ("anthropic / claude-opus-5-5 (main session)", "reviewer (bedrock/claude-opus-5-5, fresh session)"),
    ],
)
def test_the_authors_model_cannot_accept(
    change: Path, capsys: pytest.CaptureFixture[str], author: str, reviewer: str
) -> None:
    """Defect: N4 - the author's model accepts her own change, written with or without provider, case or remarks."""
    write_file(change, CHANGE + "stan.md", f"# Stan\n\nAutorka: {author}\n")
    code, out = accept(change, capsys, "spec", kto=reviewer)
    assert code == 1
    assert "names the author's model 'claude-opus-5-5'" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


@pytest.mark.parametrize(
    "stan",
    [
        "# Stan\n",
        "# Stan\n\n```text\nAutorka: anthropic/claude-opus-5-5\n```\n",
        "# Stan\n\nAutorka: `<dostawca>/<model>`\n",
        "# Stan\n\nAutorka: Claude Opus 5.5\n",
        "# Stan\n\nAutorka: anthropic/claude-opus-5-5, anthropic/claude-sonnet-5-6\n",
    ],
)
def test_acceptance_needs_a_readable_author_line(change: Path, capsys: pytest.CaptureFixture[str], stan: str) -> None:
    """Defect: with no author named (no line, an example, the template, a free-form name) anyone accepts anything."""
    write_file(change, CHANGE + "stan.md", stan)
    code, out = accept(change, capsys, "spec")
    assert code == 1
    assert "no readable `Autorka:" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_author_line_of_the_proposal_counts_without_one_in_stan(
    change: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a change without stan.md cannot be accepted, or its author in proposal.md accepts it."""
    (change / CHANGE / "stan.md").unlink()
    write_file(
        change, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z2\n\nAutorka: anthropic/claude-opus-5-5\n" + OWNER
    )
    assert accept(change, capsys, "spec", kto="claude-opus-5-5")[0] == 1
    assert accept(change, capsys, "spec", kto="claude-sonnet-5")[0] == 0


def test_acceptance_needs_a_note(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an acceptance is recorded with nothing noted about the review."""
    for evidence in ("", "   "):
        assert accept(change, capsys, "spec", evidence)[0] != 0
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_acceptance_on_a_former_verdict_file_stays_green(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: changes accepted before ADR 0019 turn red because their verdict file is no longer there to parse."""
    assert accept(change, capsys, "spec", "werdykt-spec.md", kto="google/gemini-4")[0] == 0
    base = commit(change)
    assert findings(change, capsys, "--base", base) == []
