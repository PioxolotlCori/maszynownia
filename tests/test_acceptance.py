"""U5 acceptance, `masz akceptuj` and the U0 baseline."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import commit, git, python_test, requirement, spec, write_file

from maszynownia.cli import main
from maszynownia.trace.acceptance import checksum
from maszynownia.trace.verdict import ACCEPTED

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
    write_file(repo, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z2\n")
    write_file(repo, CHANGE + "stan.md", "# Stan\n\nAutorka: `anthropic/claude-opus-5-5`\n")
    write_file(repo, CHANGE + "specs/auth/spec.md", DELTA)
    write_file(repo, CHANGE + "design.md", "# Design\n")
    write_file(repo, CHANGE + "tasks.md", "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n- [ ] 1.2 Docs\n")
    commit(repo)
    return repo


EVIDENCE = "1582896817035550832: „accepted”, 2026-12-14"


def accept(root: Path, capsys: pytest.CaptureFixture[str], stage: str, evidence: str = EVIDENCE) -> tuple[int, str]:
    return run(root, capsys, "akceptuj", "logout", "--etap", stage, "--kto", "Owner", "--dowod", evidence)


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


def test_acceptance_needs_message_quote_and_date(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an acceptance is recorded with evidence nobody can trace back to the owner's answer."""
    for evidence in ("chat", "„accepted”, 2026-12-14", "1582896817035550832, 2026-12-14", "1582896817035550832: „ok”"):
        code, out = accept(change, capsys, "spec", evidence)
        assert code == 1, evidence
        assert "--dowod" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()
    link = 'https://chat.example.invalid/m/42: "accepted", 2026-12-14'
    assert accept(change, capsys, "spec", link)[0] == 0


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


def verdict(root: Path, stage: str, decision: str = ACCEPTED, skip: str = "") -> None:
    """Write werdykt-<stage>.md the way the orchestrator does: fields and checksums of the files the stage covers."""
    names = ("proposal.md", "specs/auth/spec.md") if stage == "spec" else ("design.md", "tasks.md")
    rows = "".join(
        f"| {name} | {checksum(name, (root / CHANGE / name).read_text(encoding='utf-8'))} |\n"
        for name in names
        if name != skip
    )
    fields = (
        "- dostawca: google\n- model: gemini-4\n- data: 2026-12-19\n"
        f"- autorka: anthropic/claude-opus-5-5\n- decyzja: {decision}\n"
    )
    table = "| Plik | sha256 |\n| --- | --- |\n" + rows
    write_file(root, CHANGE + f"werdykt-{stage}.md", f"# Werdykt\n\n{fields}\n## Sumy\n\n{table}\n## Uwagi\n\nbrak\n")


def test_verdict_evidence_accepts_spec_and_plan(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the documented Z1/Z2 path (`--dowod werdykt-<etap>.md`) is refused, so no Z2 change can be accepted."""
    verdict(change, "spec")
    assert accept(change, capsys, "spec", "werdykt-spec.md")[0] == 0
    verdict(change, "plan")
    assert accept(change, capsys, "plan", "werdykt-plan.md")[0] == 0
    assert '"werdykt-plan.md"' in (change / CHANGE / "akceptacja.yaml").read_text(encoding="utf-8")


def test_verdict_with_reservations_is_refused(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a verdict with reservations (not the accepting decision) is recorded as an acceptance."""
    verdict(change, "spec", decision="ZASTRZE\u017bENIA")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert f"not {ACCEPTED}" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_verdict_with_stale_or_missing_sums_is_refused(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the spec changes after the review (or a delta was never reviewed) and still counts as accepted."""
    verdict(change, "spec")
    write_file(change, CHANGE + "proposal.md", "# Logout, rewritten after the review\n")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "proposal.md: changed after the review" in out
    verdict(change, "spec", skip="specs/auth/spec.md")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "specs/auth/spec.md: not reviewed" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_verdict_file_must_exist_and_match_the_stage(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: evidence names a verdict that is not there, or the plan's verdict accepts the spec."""
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "does not exist" in out
    verdict(change, "plan")
    code, out = accept(change, capsys, "spec", "werdykt-plan.md")
    assert code == 1
    assert "must name werdykt-spec.md" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def rewrite(root: Path, stage: str, old: str, new: str) -> None:
    path = root / CHANGE / f"werdykt-{stage}.md"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_verdict_notes_cannot_override_the_header(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a `- decyzja:` line quoted in the notes turns a verdict with reservations into an acceptance."""
    verdict(change, "spec", decision="ZASTRZE\u017bENIA")
    rewrite(change, "spec", "brak\n", f"- decyzja: {ACCEPTED}\n| proposal.md | {'0' * 64} |\n")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert f"not {ACCEPTED}" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_verdict_with_duplicate_field_or_row_is_refused(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a second checksum row or field line silently replaces the first, so the last one decides."""
    verdict(change, "spec")
    rewrite(change, "spec", "| proposal.md |", f"| proposal.md | {'0' * 64} |\n| proposal.md |")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "duplicate checksum row for 'proposal.md'" in out
    verdict(change, "spec")
    rewrite(change, "spec", "- model:", "- model: other-2\n- model:")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "duplicate field 'model'" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_verdict_edge_formats(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an unreadable verdict crashes, an empty author side passes, or uppercase checksums read as missing."""
    verdict(change, "spec")
    rewrite(change, "spec", "- autorka: anthropic/claude-opus-5-5", "- autorka: anthropic/")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "`autorka` is not <provider>/<model>" in out
    (change / CHANGE / "werdykt-spec.md").write_bytes("- decyzja: PRZYJMUJ\u0118\n".encode("cp1250"))
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "cannot be read as UTF-8" in out
    code, out = accept(change, capsys, "spec", "werdykt-plan.md")
    assert out.count("--dowod") == 1
    verdict(change, "spec")
    path = change / CHANGE / "werdykt-spec.md"
    text = path.read_text(encoding="utf-8")
    head, _, table = text.partition("## Sumy")
    path.write_text(head + "## Sumy" + re.sub(r"[0-9a-f]{64}", lambda m: m[0].upper(), table), encoding="utf-8")
    assert accept(change, capsys, "spec", "werdykt-spec.md")[0] == 0


def test_verdict_must_be_the_exact_visible_file(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a case-variant or git-ignored verdict file is accepted, so the PR diff never shows the evidence."""
    verdict(change, "spec")
    (change / CHANGE / "werdykt-spec.md").rename(change / CHANGE / "Werdykt-spec.md")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "does not exist" in out
    (change / CHANGE / "Werdykt-spec.md").unlink()
    write_file(change, ".gitignore", "werdykt-*.md\n")
    verdict(change, "spec")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "not ignored by git" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_verdict_ignores_fenced_code_and_refuses_a_second_sums_section(
    change: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a quoted example in the notes or a second `## Sumy` changes which decision and checksums count."""
    verdict(change, "spec", decision="ZASTRZE\u017bENIA")
    rewrite(change, "spec", "brak\n", f"```text\n- decyzja: {ACCEPTED}\n```\n")
    rewrite(change, "spec", "# Werdykt\n\n", f"# Werdykt\n\n```text\n- decyzja: {ACCEPTED}\n```\n")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert f"not {ACCEPTED}" in out
    verdict(change, "spec")
    rewrite(change, "spec", "brak\n", f"## Sumy\n\n| proposal.md | {'0' * 64} |\n")
    code, out = accept(change, capsys, "spec", "werdykt-spec.md")
    assert code == 1
    assert "duplicate section 'Sumy'" in out
