"""The small change (ADR 0019): one acceptance for spec and plan, only when its conditions hold and can be read."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import OWNER, commit, git, python_test, requirement, spec, write_file
from process import CHANGE, DELTA, messages, run

SMALL = "ma\u0142a"  # the Polish word of the mode line
MODE = f"**Tryb**: {SMALL}"
PROPOSAL = f"# Logout\n\n{MODE}\n\n**Klasa**: Z2\n\nAutorka: anthropic/claude-opus-5-5\n{OWNER}"
TASKS = "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n- [ ] 1.2 Docs\n"  # 1.2 keeps the change open
# What a hand-written akceptacja.yaml looks like; the checksums do not matter for the conditions.
FORGED = "".join(
    f'{stage}:\n  kto: "x"\n  kiedy: "2026-12-27"\n  dowod: "x"\n  sha256:\n    "proposal.md": "0"\n'
    for stage in ("spec", "plan")
)


def scenarios(count: int) -> str:
    titles = [f"AUTH-002.{n} Case {n}" for n in range(1, count + 1)]
    return "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", *titles)


def tasks_for(count: int) -> str:
    return "".join(f"- [ ] 1.{n} Case (AUTH-002.{n})\n" for n in range(1, count + 1))


@pytest.fixture
def small(repo: Path) -> Path:
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, CHANGE + "proposal.md", PROPOSAL)
    write_file(repo, CHANGE + "specs/auth/spec.md", DELTA)
    write_file(repo, CHANGE + "tasks.md", TASKS)
    commit(repo)
    return repo


def accept(root: Path, capsys: pytest.CaptureFixture[str], *args: str, note: str = "review: ok") -> tuple[int, str]:
    return run(root, capsys, "akceptuj", "logout", "--kto", "Owner", "--dowod", note, *args)


def u5(root: Path, capsys: pytest.CaptureFixture[str]) -> list[str]:
    return messages(root, capsys, "--base", "HEAD").get("U5", [])


def build(root: Path) -> None:
    write_file(root, "src/app.py", "x = 1\n")
    write_file(root, CHANGE + "tasks.md", TASKS.replace("[ ] 1.1", "[x] 1.1"))
    write_file(root, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))


def test_one_acceptance_allows_the_code(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a small change accepted once is still red with its code, or `stan` does not show it as planned."""
    base = git(small, "rev-parse", "HEAD")
    assert accept(small, capsys)[0] == 0
    build(small)
    assert messages(small, capsys, "--base", base) == {}
    _, out = run(small, capsys, "stan", "--json")
    assert json.loads(out)["changes"][0]["stage"] == "plan_accepted"


@pytest.mark.parametrize(
    ("name", "text", "why"),
    [
        ("proposal.md", PROPOSAL.replace("Z2", "Z3"), "exactly one class line"),
        ("proposal.md", PROPOSAL.replace("**Klasa**: Z2", ""), "exactly one class line"),
        ("proposal.md", PROPOSAL + "\n**Klasa**: Z3\n", "exactly one class line"),
        ("proposal.md", PROPOSAL + "\n```\n**Klasa**: Z3\n```\n", "exactly one class line"),
        ("proposal.md", PROPOSAL.replace("**Klasa**: Z2", "<!--\n**Klasa**: Z2\n-->"), "exactly one class line"),
        ("specs/auth/spec.md", scenarios(9), "9 scenarios"),
        ("specs/auth/spec.md", scenarios(8) + "\n #### Scenario: AUTH-002.9 Case 9\n", "9 scenarios"),
        ("specs/auth/spec.md", DELTA + "## REMOVED Requirements\n\n### Requirement: Login\n", "no REMOVED"),
        ("specs/auth/spec.md", DELTA + "## Renamed Requirements\n\n- FROM: a\n- TO: b\n", "no REMOVED"),
        ("specs/auth/spec.md", DELTA + "Text `<!--`.\n\n## RENAMED Requirements\n\n- FROM: a\n", "no REMOVED"),
        ("specs/auth/spec.md", DELTA + "```\n" + scenarios(9), "cannot be read reliably"),
        ("specs/auth/spec.md", DELTA + "```x`\n" + scenarios(9) + "```\n", "cannot be read reliably"),
    ],
)
def test_conditions_refuse_the_short_path(
    small: Path, capsys: pytest.CaptureFixture[str], name: str, text: str, why: str
) -> None:
    """Defect: a change for the full path (Z3, unclear class, too big, removes, unreadable) gets the short one."""
    write_file(small, CHANGE + name, text)
    write_file(small, CHANGE + "tasks.md", tasks_for(9))
    code, out = accept(small, capsys)
    assert code == 1
    assert why in out
    assert not (small / CHANGE / "akceptacja.yaml").exists()
    write_file(small, CHANGE + "akceptacja.yaml", FORGED)
    assert any(why in line for line in u5(small, capsys))


def test_proposal_that_is_not_utf8_is_not_small(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a file that cannot be read still opens the short path."""
    (small / CHANGE / "proposal.md").write_bytes(PROPOSAL.encode("utf-8") + b"\xff\n")
    code, out = accept(small, capsys)
    assert code == 1
    assert "is a full change" in out
    assert not (small / CHANGE / "akceptacja.yaml").exists()


def test_eight_scenarios_are_still_small(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the limit is off by one and the biggest allowed small change is refused."""
    write_file(small, CHANGE + "specs/auth/spec.md", scenarios(8))
    write_file(small, CHANGE + "tasks.md", tasks_for(8))
    assert accept(small, capsys)[0] == 0
    assert u5(small, capsys) == []


@pytest.mark.parametrize("line", ["**Tryb**: mala", f"**Tryb:** {SMALL}", f"**tryb**: {SMALL.title()}", f"- {MODE}"])
def test_misspelled_mode_is_an_error(small: Path, capsys: pytest.CaptureFixture[str], line: str) -> None:
    """Defect: a typo in the mode line changes the path without anybody noticing."""
    write_file(small, CHANGE + "proposal.md", PROPOSAL.replace(MODE, line))
    assert any("unknown mode line" in found for found in u5(small, capsys))
    code, out = accept(small, capsys)
    assert code == 1
    assert "unknown mode line" in out


@pytest.mark.parametrize("wrapped", [f"```\n{MODE}\n```", f"<!--\n{MODE}\n-->", ""])
def test_change_without_the_mode_line_stays_full(small: Path, capsys: pytest.CaptureFixture[str], wrapped: str) -> None:
    """Defect: a full change (no mode line, or one only in code or a comment) is accepted at once, or cannot be."""
    write_file(small, CHANGE + "proposal.md", PROPOSAL.replace(MODE, wrapped))
    code, out = accept(small, capsys)
    assert code == 1
    assert "is a full change" in out
    assert not (small / CHANGE / "akceptacja.yaml").exists()
    assert accept(small, capsys, "--etap", "spec")[0] == 0
    assert accept(small, capsys, "--etap", "plan")[0] == 0


def test_small_change_takes_no_stage_and_withdraws_both(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: half of a small change is accepted or withdrawn, leaving code allowed by the rest."""
    file = small / CHANGE / "akceptacja.yaml"
    code, out = accept(small, capsys, "--etap", "spec")
    assert code == 1
    assert "without --etap" in out
    assert not file.exists()
    assert accept(small, capsys)[0] == 0
    assert run(small, capsys, "akceptuj", "logout", "--etap", "plan", "--wycofaj")[0] == 1
    assert "plan:" in file.read_text(encoding="utf-8")
    assert run(small, capsys, "akceptuj", "logout", "--wycofaj")[0] == 0
    assert not file.exists()


def test_small_change_that_grew_needs_its_plan_accepted_again(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a small change turned into a full Z3 one keeps the plan acceptance of the short path."""
    secure = "bezpiecze\u0144stwo: tokens, no findings"  # Z3 needs it (ADR 0021)
    assert accept(small, capsys)[0] == 0
    write_file(small, CHANGE + "proposal.md", PROPOSAL.replace(MODE + "\n\n", "").replace("Z2", "Z3"))
    assert accept(small, capsys, "--etap", "spec", note=secure)[0] == 0
    assert "plan:" not in (small / CHANGE / "akceptacja.yaml").read_text(encoding="utf-8")
    build(small)
    assert any("plan" in line for line in u5(small, capsys))
    assert accept(small, capsys, "--etap", "plan", note=secure)[0] == 0
    assert u5(small, capsys) == []


def test_one_failing_stage_writes_nothing(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the spec entry is written although the plan of the same acceptance is not ready."""
    write_file(small, CHANGE + "tasks.md", "- [ ] 1.1 Endpoint\n")
    code, out = accept(small, capsys)
    assert code == 1
    assert "no task covers scenario AUTH-002.1" in out
    assert not (small / CHANGE / "akceptacja.yaml").exists()


def test_archived_small_change_is_checked_too(small: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the conditions stop counting once the change is archived in the same diff."""
    base = git(small, "rev-parse", "HEAD")
    write_file(small, CHANGE + "proposal.md", PROPOSAL.replace("Z2", "Z3"))
    write_file(small, CHANGE + "akceptacja.yaml", FORGED)
    archived = small / "openspec/changes/archive/2026-12-27-logout"
    archived.parent.mkdir(parents=True)
    (small / CHANGE).rename(archived)
    write_file(small, "openspec/specs/auth/spec.md", spec(requirement("AUTH-002", "Logout", "AUTH-002.1 Out")))
    found = messages(small, capsys, "--base", base)["U5"]
    assert any("exactly one class line" in line for line in found)
