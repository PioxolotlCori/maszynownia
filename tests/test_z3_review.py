"""ADR 0017: a Z3 change is accepted on an other-provider verdict only together with a security review in it."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import commit, write_file
from process import CHANGE, accept_on_verdict, make_change, messages, run, verdict

from maszynownia.trace.verdict import ACCEPTED

SECURITY = f"- bezpieczenstwo: {ACCEPTED}"
AUTHOR = "anthropic/claude-opus-5-5"
CHECKED = "## Bezpiecze\u0144stwo\n\n- uprawnienia: the role check in the API cannot be bypassed\n"


@pytest.fixture
def z3(repo: Path) -> Path:
    """A Z3 change by an anthropic author, committed, nothing accepted yet."""
    return make_change(repo, klass="Z3")


def z3_verdict(root: Path, *extra: str, sections: str = "", reviewer: str = "google", model: str = "gemini-4") -> None:
    """A verdict by `reviewer` on the AUTHOR's spec, with `extra` header lines and `sections` after the sums."""
    header = (f"- dostawca: {reviewer}", f"- model: {model}", "- data: 2026-12-20", f"- autorka: {AUTHOR}")
    verdict(root, *header, f"- decyzja: {ACCEPTED}", *extra, sections=sections)


def u5(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    return messages(root, capsys, "--base", base).get("U5", [])


def test_z3_verdict_with_security_review_is_accepted_and_u5_green(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a Z3 change still waits for the owner although an other-provider security review accepted it."""
    z3_verdict(z3, SECURITY, sections=CHECKED)
    assert accept_on_verdict(z3, capsys)[0] == 0
    base = commit(z3)
    assert u5(z3, capsys, base) == []


@pytest.mark.parametrize(
    ("extra", "sections", "expected"),
    [
        ((), CHECKED, "bezpieczenstwo"),  # no security decision in the header
        ((SECURITY,), "", "## Bezpiecze\u0144stwo"),  # no section with what was checked
        ((SECURITY,), "## Bezpiecze\u0144stwo\n\nbrak\n", "## Bezpiecze\u0144stwo"),  # prose, no checked trigger
        ((SECURITY,), "## Bezpiecze\u0144stwo\n\n```text\n- sekrety: ok\n```\n", "## Bezpiecze\u0144stwo"),  # fenced
        ((SECURITY,), "## Uwagi\n\n- sekrety: ok\n", "## Bezpiecze\u0144stwo"),  # another section
        (("- bezpieczenstwo: ZASTRZE\u017bENIA",), CHECKED, "security review is"),  # reservations
        (("- bezpieczenstwo: tak",), CHECKED, "security review is"),  # not the decision word
    ],
    ids=["no-field", "no-section", "prose", "fenced", "other-section", "reservations", "not-the-decision-word"],
)
def test_z3_verdict_without_security_review_is_refused(
    z3: Path, capsys: pytest.CaptureFixture[str], extra: tuple[str, ...], sections: str, expected: str
) -> None:
    """Defect: a Z3 change passes on a plain verdict, an empty or hidden security section, or security reservations."""
    z3_verdict(z3, *extra, sections=sections)
    code, out = accept_on_verdict(z3, capsys)
    assert code == 1
    assert expected in out
    assert not (z3 / CHANGE / "akceptacja.yaml").exists()


def test_z3_security_review_does_not_lift_n4(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a security review written by the author's own provider accepts a Z3 change."""
    z3_verdict(z3, SECURITY, sections=CHECKED, reviewer="anthropic", model="claude-sonnet-5")
    code, out = accept_on_verdict(z3, capsys)
    assert code == 1
    assert "is the author's" in out


def test_duplicate_security_section_is_refused(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a second security section adds or replaces the checked triggers after the review."""
    z3_verdict(z3, SECURITY, sections=CHECKED + "\n" + CHECKED)
    code, out = accept_on_verdict(z3, capsys)
    assert code == 1
    assert "duplicate section" in out


def test_u5_rechecks_the_security_review(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the security section is dropped after a Z3 acceptance, or a Z2 change becomes Z3, and CI stays green."""
    z3_verdict(z3, SECURITY, sections=CHECKED)
    assert accept_on_verdict(z3, capsys)[0] == 0
    base = commit(z3)
    path = z3 / CHANGE / "werdykt-spec.md"
    path.write_text(path.read_text(encoding="utf-8").replace(CHECKED, ""), encoding="utf-8")
    assert any("## Bezpiecze\u0144stwo" in line for line in u5(z3, capsys, base))
    write_file(z3, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z2\n")
    verdict(z3)
    assert accept_on_verdict(z3, capsys)[0] == 0
    base = commit(z3)
    write_file(z3, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z3\n")
    found = u5(z3, capsys, base)
    assert any("needs a security review" in line for line in found)


def test_security_reservations_refuse_a_z2_verdict_too(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an optional security review with reservations is ignored below Z3 and the change is accepted."""
    make_change(repo)
    z3_verdict(repo, "- bezpieczenstwo: ZASTRZE\u017bENIA")
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1
    assert "security review is" in out


def test_owner_answer_still_accepts_z3(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the owner's answer (needed for customer production) no longer accepts a Z3 change."""
    dowod = "1582896817035550832: \u201etak\u201d, 2026-12-20"
    code, _ = run(z3, capsys, "akceptuj", "logout", "--etap", "spec", "--kto", "Owner", "--dowod", dowod)
    assert code == 0
    base = commit(z3)
    assert u5(z3, capsys, base) == []
