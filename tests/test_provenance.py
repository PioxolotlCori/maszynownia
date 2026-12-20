"""N4 (ADR 0014, 0017): a verdict by another provider than the author (Z3: with a security review), rechecked in U5."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit, write_file
from process import CHANGE, accept_on_verdict, make_change, messages, run, verdict

from maszynownia.trace.verdict import ACCEPTED

REAL_AUTHOR = "anthropic/claude-opus-5-5"


@pytest.fixture
def change(repo: Path) -> Path:
    return make_change(repo)


@pytest.fixture
def accepted(change: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """The spec accepted on a valid verdict; returns the base commit (everything committed)."""
    verdict(change)
    assert accept_on_verdict(change, capsys)[0] == 0
    return commit(change)


def u5(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    return messages(root, capsys, "--base", base).get("U5", [])


def test_u5_rechecks_decision_sums_stage_and_presence(
    change: Path, accepted: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: N4 - after acceptance the verdict is turned into reservations or deleted, and CI stays green."""
    path = change / CHANGE / "werdykt-spec.md"
    good = path.read_text(encoding="utf-8")
    path.write_text(good.replace(ACCEPTED, "ZASTRZE\u017bENIA"), encoding="utf-8")
    assert any("not " + ACCEPTED in line for line in u5(change, capsys, accepted))
    path.unlink()
    assert any("werdykt-spec.md" in line for line in u5(change, capsys, accepted))
    path.write_text(good, encoding="utf-8")
    yaml = change / CHANGE / "akceptacja.yaml"
    yaml.write_text(yaml.read_text(encoding="utf-8").replace('"werdykt-spec.md"', '"Werdykt-spec.md"'), "utf-8")
    assert any("must name werdykt-spec.md" in line for line in u5(change, capsys, accepted))


def test_reviewer_provider_must_be_a_bare_other_provider(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - an empty, quoted or decorated `dostawca` (`anthropic`, anthropic/x) passes as another provider."""
    for reviewer in ("", "`anthropic`", "anthropic/claude", "Anthropic (claude)", '"ANTHROPIC"'):
        verdict(change, reviewer=reviewer)
        code, out = accept_on_verdict(change, capsys)
        assert code == 1, reviewer
        assert "dostawca" in out or "is the author's" in out, reviewer
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_provider_aliases_and_model_family(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - the author's provider reviews under an alias, through a gateway or with a mislabelled model."""
    make_change(repo, author=REAL_AUTHOR)
    cases = (("claude", "claude-sonnet-5"), ("opencode", "anthropic/claude-sonnet-5"), ("google", "claude-sonnet-5"))
    for reviewer, model in cases:
        verdict(repo, reviewer=reviewer, model=model, author=REAL_AUTHOR)
        assert accept_on_verdict(repo, capsys)[0] == 1, (reviewer, model)
    verdict(repo, reviewer="google", model="gemini-4-neon-high", author=REAL_AUTHOR)
    assert accept_on_verdict(repo, capsys)[0] == 0


def test_verdict_author_must_be_the_author_of_stan_md(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - the verdict reviews a different author (model) than stan.md names, or backticks break the match."""
    verdict(change, author="anthropic/claude-haiku-5")
    code, out = accept_on_verdict(change, capsys)
    assert code == 1
    assert "author" in out
    verdict(change, author="`anthropic/claude-opus-5-5`")
    assert accept_on_verdict(change, capsys)[0] == 0


def test_class_and_author_lines_are_read_strictly(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - a second `**Klasa**: Z3 (...)` line or a fenced example decides the class of the change."""
    write_file(change, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z3 (poluzowanie bramki)\n\n**Klasa**: Z2\n")
    verdict(change)
    assert accept_on_verdict(change, capsys)[0] == 1
    write_file(change, CHANGE + "proposal.md", "# Logout\n\n```text\n**Klasa**: Z3\n```\n\n**Klasa**: Z2\n")
    write_file(
        change,
        CHANGE + "stan.md",
        "# Stan\n\nAutorka: `anthropic/claude-opus-5-5`\nAutorka: `google/gemini-4` (stary zapis)\n",
    )
    verdict(change)
    code, out = accept_on_verdict(change, capsys)
    assert code == 1
    assert "Autorka" in out and "Klasa" not in out
    write_file(change, CHANGE + "stan.md", "# Stan\n\nAutorka: `anthropic/claude-opus-5-5`\n")
    assert accept_on_verdict(change, capsys)[0] == 0


def test_u5_rejects_a_verdict_once_the_change_is_z3(
    change: Path, accepted: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: N4 - the class is raised to Z3 after a verdict with no security review, and the verdict still counts."""
    write_file(change, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z3\n")
    assert any("class Z3 needs a security review" in line for line in u5(change, capsys, accepted))


def test_stan_reports_verdict_problems_like_u5(change: Path, accepted: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - `masz stan` shows a current acceptance while U5 fails on the verdict behind it."""
    (change / CHANGE / "werdykt-spec.md").unlink()
    code, out = run(change, capsys, "stan", "--json")
    assert code == 0
    (state,) = json.loads(out)["changes"]
    assert state["acceptances"]["spec"]["current"] is False
    assert any("werdykt-spec.md" in problem for problem in state["acceptances"]["spec"]["problems"])


@pytest.mark.parametrize(
    ("reviewer", "model"),
    [
        ("antropic", "m-1"),  # a typo is not another provider
        ("openrouter", "openrouter/opus-5-5"),  # a gateway is not a provider
        ("opencode", "m-1"),
        ("google", "claude3-5-sonnet"),  # the model's family decides, whatever the spelling
        ("google", "us.anthropic.claude-sonnet-5:0"),
        ("google", "sonnet-5"),
        ("google", "my claude"),  # no spaces in a model name
        ("google", "my\tclaude"),
        ("google", "``"),  # an empty name in backticks
    ],
)
def test_reviewer_must_be_a_known_provider_of_its_own_model(
    repo: Path, capsys: pytest.CaptureFixture[str], reviewer: str, model: str
) -> None:
    """Defect: N4 - a typo, a gateway or a mis-spelled model family passes as a different provider."""
    make_change(repo, author=REAL_AUTHOR)
    verdict(repo, reviewer=reviewer, model=model, author=REAL_AUTHOR)
    assert accept_on_verdict(repo, capsys)[0] == 1


@pytest.mark.parametrize("writer", ["claude-code/claude-opus-5-5", "opencode/claude-opus-5-5", "x-ai/grok-3"])
def test_author_provider_is_known_and_checked_against_its_model(
    repo: Path, capsys: pytest.CaptureFixture[str], writer: str
) -> None:
    """Defect: N4 - the author is written as a tool or alias, so the author's own provider reviews unnoticed."""
    make_change(repo, author=writer)
    reviewer, model = ("xai", "grok-4") if "grok" in writer else ("anthropic", "claude-sonnet-5")
    verdict(repo, reviewer=reviewer, model=model, author=writer)
    assert accept_on_verdict(repo, capsys)[0] == 1
