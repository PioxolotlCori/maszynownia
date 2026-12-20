"""ADR 0017: a Z3 change is accepted on an other-provider verdict only together with a security review in it."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
from conftest import commit, write_file
from process import CHANGE, accept_on_verdict, make_change, messages, run, verdict

from maszynownia.trace.acceptance import checksum
from maszynownia.trace.verdict import ACCEPTED

SECURITY = f"- bezpieczenstwo: {ACCEPTED}"
AUTHOR = "anthropic/claude-opus-5-5"
HEADING = "## Bezpiecze\u0144stwo"
CHECKED = f"{HEADING}\n\n- uprawnienia: the role check in the API cannot be bypassed\n"
RESERVATIONS = "- bezpieczenstwo: ZASTRZE\u017bENIA"
NO_ITEM = "at least one list item with text"


@pytest.fixture
def z3(repo: Path) -> Path:
    """A Z3 change by an anthropic author, committed, nothing accepted yet."""
    return make_change(repo, klass="Z3")


def z3_verdict(root: Path, *extra: str, sections: str = "", reviewer: str = "google", model: str = "gemini-4") -> None:
    """A verdict by `reviewer` on the AUTHOR's spec, with `extra` header lines and `sections` after the sums."""
    header = (f"- dostawca: {reviewer}", f"- model: {model}", "- data: 2026-12-20", f"- autorka: {AUTHOR}")
    verdict(root, *header, f"- decyzja: {ACCEPTED}", *extra, sections=sections)


def plan_verdict(root: Path, *extra: str, sections: str = CHECKED) -> None:
    """werdykt-plan.md by another provider for the current tasks.md, with `extra` header lines."""
    header = ("- dostawca: google", "- model: gemini-4", "- data: 2026-12-20", f"- autorka: {AUTHOR}")
    row = f"| tasks.md | {checksum('tasks.md', (root / CHANGE / 'tasks.md').read_text(encoding='utf-8'))} |\n"
    table = f"## Sumy\n\n| Plik | sha256 |\n| --- | --- |\n{row}"
    text = "# W\n\n" + "\n".join((*header, f"- decyzja: {ACCEPTED}", *extra)) + "\n\n" + table + "\n" + sections
    write_file(root, CHANGE + "werdykt-plan.md", text)


def accept_plan(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    return run(
        root, capsys, "akceptuj", "logout", "--etap", "plan", "--kto", "google/gemini-4", "--dowod", "werdykt-plan.md"
    )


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
        ((SECURITY,), "", NO_ITEM),  # no section with what was checked
        ((SECURITY,), f"{HEADING}\n\nbrak\n", NO_ITEM),  # prose, no list item
        ((SECURITY,), f"{HEADING}\n\n```text\n- sekrety: ok\n```\n", NO_ITEM),  # fenced
        ((SECURITY,), "## Uwagi\n\n- sekrety: ok\n", NO_ITEM),  # another section
        ((RESERVATIONS,), CHECKED, "decision"),  # reservations
        (("- bezpieczenstwo: tak",), CHECKED, "decision"),  # not the decision word
        (("- bezpieczenstwo: przyjmuj\u0119",), CHECKED, "decision"),  # lower case
        (("- bezpieczenstwo: PRZYJMUJE",), CHECKED, "decision"),  # without the diacritic
        ((f"- bezpieczenstwo: {unicodedata.normalize('NFD', ACCEPTED)}",), CHECKED, "decision"),  # decomposed
        (("- bezpieczenstwo:",), CHECKED, "decision"),  # empty value
        ((SECURITY, RESERVATIONS), CHECKED, "duplicate field"),  # a second field overrides the first
        ((SECURITY,), f"<!--\n{CHECKED}-->\n", NO_ITEM),  # the whole section in a comment
        ((SECURITY,), "## bezpiecze\u0144stwo\n\n- sekrety: ok\n", NO_ITEM),  # heading in lower case
        ((SECURITY,), "### Bezpiecze\u0144stwo\n\n- sekrety: ok\n", NO_ITEM),  # a third-level heading
        ((f"<!-- {SECURITY} -->",), CHECKED, "needs a security review"),  # the field in a comment
        (("<!--", SECURITY, "-->"), CHECKED, "needs a security review"),  # the field in a comment block
        ((), f"{SECURITY}\n\n{CHECKED}", "needs a security review"),  # the field after `## Sumy`
    ],
    ids=[
        "no-field",
        "no-section",
        "prose",
        "fenced",
        "other-section",
        "reservations",
        "not-the-decision-word",
        "lower-case",
        "no-diacritic",
        "nfd",
        "empty",
        "duplicate-field",
        "commented-section",
        "lower-case-heading",
        "h3-heading",
        "commented-field",
        "field-in-comment-block",
        "field-after-sums",
    ],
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


@pytest.mark.parametrize(
    "item",
    [
        "<!--\n- sekrety: ok\n-->",
        "- <!-- sekrety: ok -->",
        "- <!-- sekrety: ok",
        "- - -",
        "* * *",
        "- -",
        "- [ ]",
        "- [x]",
        "- .",
        "- \u200b",
        "~~~\n- sekrety: ok\n~~~",
        "    - sekrety: ok",
        "- <!--\n- sekrety: ok\n-->",
        "brak <!--\n- sekrety: ok\n-->",
        "- 1.",
        "- - [x]",
        "- [x]<!-- -->",
        "- <!-- --> [x]",
    ],
    ids=[
        "comment-block",
        "inline-comment",
        "open-comment",
        "break",
        "star-break",
        "dash",
        "box",
        "ticked-box",
        "dot",
        "zero-width",
        "tilde-fence",
        "indented-code",
        "comment-after-marker",
        "comment-after-prose",
        "nested-number",
        "nested-box",
        "box-then-comment",
        "comment-then-box",
    ],
)
def test_hidden_or_empty_security_items_do_not_count(z3: Path, capsys: pytest.CaptureFixture[str], item: str) -> None:
    """Defect: a list item in a comment or code, a thematic break or an item without text passes as a review."""
    z3_verdict(z3, SECURITY, sections=f"{HEADING}\n\n{item}\n")
    code, out = accept_on_verdict(z3, capsys)
    assert code == 1
    assert NO_ITEM in out


@pytest.mark.parametrize("item", ["- [x] sekrety: token only in an environment variable", "1. uprawnienia: ok"])
def test_ticked_or_numbered_items_with_text_count(z3: Path, capsys: pytest.CaptureFixture[str], item: str) -> None:
    """Defect: the item check is so strict that a ticked or numbered item with text is refused."""
    z3_verdict(z3, SECURITY, sections=f"{HEADING}\n\n{item}\n")
    assert accept_on_verdict(z3, capsys)[0] == 0


def test_field_and_section_order_does_not_matter(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a valid Z3 verdict with the security field first and its section before the sums is refused."""
    rows = "".join(
        f"| {name} | {checksum(name, (z3 / CHANGE / name).read_text(encoding='utf-8'))} |\n"
        for name in ("proposal.md", "specs/auth/spec.md")
    )
    header = (SECURITY, f"- autorka: {AUTHOR}", f"- decyzja: {ACCEPTED}", "- model: gemini-4", "- dostawca: google")
    text = "# W\n\n" + "\n".join((*header, "- data: 2026-12-20")) + f"\n\n{CHECKED}\n## Sumy\n\n"
    write_file(z3, CHANGE + "werdykt-spec.md", text + f"| Plik | sha256 |\n| --- | --- |\n{rows}")
    assert accept_on_verdict(z3, capsys)[0] == 0


def test_z3_plan_needs_the_security_review_too(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the plan of a Z3 change is accepted on a verdict without a security review, or loses it unnoticed."""
    z3_verdict(z3, SECURITY, sections=CHECKED)
    assert accept_on_verdict(z3, capsys)[0] == 0
    plan_verdict(z3, sections="")
    code, out = accept_plan(z3, capsys)
    assert code == 1 and NO_ITEM in out
    plan_verdict(z3)
    code, out = accept_plan(z3, capsys)
    assert code == 1 and "needs a security review" in out
    plan_verdict(z3, SECURITY)
    assert accept_plan(z3, capsys)[0] == 0
    base = commit(z3)
    assert u5(z3, capsys, base) == []
    plan_verdict(z3, RESERVATIONS)
    assert any("werdykt-plan.md: security review is" in line for line in u5(z3, capsys, base))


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


@pytest.mark.parametrize("field", [RESERVATIONS, None], ids=["reservations", "removed"])
def test_u5_rechecks_the_security_field(z3: Path, capsys: pytest.CaptureFixture[str], field: str | None) -> None:
    """Defect: the security decision is changed to reservations or removed after a Z3 acceptance, and CI stays green."""
    z3_verdict(z3, SECURITY, sections=CHECKED)
    assert accept_on_verdict(z3, capsys)[0] == 0
    base = commit(z3)
    path = z3 / CHANGE / "werdykt-spec.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(SECURITY + "\n", "" if field is None else field + "\n"), encoding="utf-8")
    expected = "needs a security review" if field is None else "decision"
    assert any(expected in line for line in u5(z3, capsys, base))


def test_security_reservations_refuse_a_z2_verdict_too(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an optional security review with reservations is ignored below Z3 and the change is accepted."""
    make_change(repo)
    z3_verdict(repo, RESERVATIONS)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1
    assert "security review is" in out


def test_misspelt_security_field_refuses_a_z2_verdict(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: reservations under a misspelt field name (with Polish letters) are ignored and the change is accepted."""
    make_change(repo)
    z3_verdict(repo, "- bezpiecze\u0144stwo: ZASTRZE\u017bENIA")
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1
    assert "spelt exactly 'bezpieczenstwo'" in out


def test_owner_answer_still_accepts_z3(z3: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the owner's answer (needed for customer production) no longer accepts a Z3 change."""
    dowod = "1582896817035550832: \u201etak\u201d, 2026-12-20"
    code, _ = run(z3, capsys, "akceptuj", "logout", "--etap", "spec", "--kto", "Owner", "--dowod", dowod)
    assert code == 0
    base = commit(z3)
    assert u5(z3, capsys, base) == []
