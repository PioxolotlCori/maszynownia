"""ADR 0015: a substitute review by the author's provider, only after a failed attempt and with a backlog entry."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import commit, write_file
from process import accept_on_verdict, make_change, messages, verdict

from maszynownia.trace.verdict import ACCEPTED

AUTHOR = "anthropic/claude-opus-5-5"
ATTEMPT = "- proba: 2026-12-19 agy: quota exhausted"


def substitute(root: Path, *extra: str, model: str = "claude-sonnet-5-5") -> None:
    verdict(
        root,
        "- dostawca: anthropic",
        f"- model: {model}",
        "- data: 2026-12-19",
        f"- autorka: {AUTHOR}",
        f"- decyzja: {ACCEPTED}",
        "- niezaleznosc: zastepcza",
        *extra,
    )


def test_substitute_review_needs_attempt_other_model_and_backlog(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the author's provider accepts its own spec without a failed attempt, with its own model or unlisted."""
    make_change(repo, author=AUTHOR)
    substitute(repo, ATTEMPT)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and ".masz/zalegle-recenzje.md" in out
    write_file(repo, ".masz/zalegle-recenzje.md", "# Backlog\n\n- logout (spec, 2026-12-19)\n")
    substitute(repo)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "proba" in out
    substitute(repo, ATTEMPT, model="claude-opus-5-5")
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "another model" in out
    substitute(repo, ATTEMPT)
    assert accept_on_verdict(repo, capsys)[0] == 0


def test_same_provider_without_the_substitute_mark_is_still_n4(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a backlog entry alone lets the author's provider accept as if it were another provider."""
    make_change(repo, author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    verdict(repo, reviewer="anthropic", model="claude-sonnet-5-5", author=AUTHOR)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "is the author's" in out


def test_substitute_never_accepts_z3_and_u5_rechecks_the_backlog(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a substitute review accepts a Z3 change, or the backlog line is dropped later and CI stays green."""
    make_change(repo, klass="Z3", author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    substitute(repo, ATTEMPT)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "only by the owner" in out
    make_change(repo, author=AUTHOR)
    substitute(repo, ATTEMPT)
    assert accept_on_verdict(repo, capsys)[0] == 0
    base = commit(repo)
    write_file(repo, ".masz/zalegle-recenzje.md", "# Backlog\n")
    found = messages(repo, capsys, "--base", base).get("U5", [])
    assert any("zalegle-recenzje" in line for line in found)


def test_unknown_independence_value_is_refused(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a typo like `niezaleznosc: zastepczo` silently falls back to a normal verdict."""
    make_change(repo, author=AUTHOR)
    verdict(
        repo,
        "- dostawca: google",
        "- model: gemini-4",
        "- data: 2026-12-19",
        f"- autorka: {AUTHOR}",
        f"- decyzja: {ACCEPTED}",
        "- niezaleznosc: zastepczo",
    )
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "niezaleznosc" in out
