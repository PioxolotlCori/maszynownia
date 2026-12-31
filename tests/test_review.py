"""ADR 0021: another model than the author's is enough for every class; same model and Z3 without security stay out."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import OWNER, commit, git, python_test, write_file
from process import CHANGE, accept, make_change, messages, run

from maszynownia.trace.models import names_model

AUTHOR = "anthropic/claude-opus-5-5"
OTHER = "anthropic/claude-sonnet-5-5"
SECURITY = "bezpiecze\u0144stwo"
SAFE = f"no remarks; {SECURITY}: roles are checked in the API, no secret in logs"
FOUND = f"{OTHER}: znaleziono: a dead test; poprawiono: the test"


@pytest.fixture
def change(repo: Path) -> Path:
    return make_change(repo, klass="Z3", author=AUTHOR)


def propose(root: Path, text: str) -> None:
    write_file(root, CHANGE + "proposal.md", "# Logout\n\n" + text + "\n" + OWNER)


def built(root: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """Both acceptances by another model of the author's provider, then the code; returns the revision before."""
    base = git(root, "rev-parse", "HEAD")
    for stage in ("spec", "plan"):
        code, out = accept(root, capsys, OTHER, SAFE, stage)
        assert code == 0, out
    write_file(root, "src/app.py", "x = 1\n")
    write_file(root, CHANGE + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n")
    write_file(root, "tests/test_logout.py", python_test("test_logout", "AUTH-002.1"))
    return base


def test_z3_passes_without_another_provider(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: with the other provider out of quota a Z3 change waits, or needs a trial or a list of overdue reviews."""
    base = built(change, capsys)
    assert not (change / ".masz/zalegle-recenzje.md").exists()
    assert "U5" not in messages(change, capsys, "--base", base)
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", f"{FOUND}; {SECURITY}: tokens, no findings")
    assert code == 0, out


def test_former_substitute_acceptance_stays_green(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a verdict with `proba` or the list of overdue reviews, both from ADR 0015, turns a repository red."""
    overdue = "# Zaleg\u0142e recenzje\n\n- logout: spec, plan, 2026-12-24\n"
    write_file(change, ".masz/zalegle-recenzje.md", overdue)
    verdict = "- decyzja: PRZYJMUJ\u0118\n- niezaleznosc: zastepcza\n- proba: 2026-12-24 tool: quota\n"
    for stage in ("spec", "plan"):
        write_file(change, CHANGE + f"werdykt-{stage}.md", verdict)
    base = built(change, capsys)
    file = change / CHANGE / "akceptacja.yaml"
    file.write_text(file.read_text(encoding="utf-8").replace(SAFE, "werdykt-spec.md"), encoding="utf-8")
    commit(change)
    assert {"L1", "L3", "U5"}.isdisjoint(messages(change, capsys, "--base", base))
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", f"{FOUND}; {SECURITY}: tokens, no findings")
    assert code == 0, out
    assert (change / ".masz/zalegle-recenzje.md").read_text(encoding="utf-8") == overdue


@pytest.mark.parametrize(
    "note",
    [
        "no remarks",
        f"{SECURITY}",
        f"{SECURITY}:",
        f"{SECURITY}: brak",
        f"{SECURITY}: ok; the rest is fine",
        f"{SECURITY}: ; the rest is fine",
        f"{SECURITY}: <co>",
        f"{SECURITY}: nie dotyczy.",
        f"{SECURITY}: <wynik recenzji>",
        f"{SECURITY}: <what was checked and the result>",
        f"{SECURITY}: **<anything>**",
        f"{SECURITY}: **brak**",
        f"{SECURITY}: - ok",
        f"{SECURITY}: nie sprawdzono",
        f"{SECURITY}: none",
        f"{SECURITY}: n.d.",
        f"{SECURITY}: TODO",
        f"{SECURITY}: x",
    ],
)
def test_z3_needs_a_security_review(change: Path, capsys: pytest.CaptureFixture[str], note: str) -> None:
    """Defect: a change of the highest risk is accepted or closed with no word on its security review."""
    code, out = accept(change, capsys, OTHER, note)
    assert (code, "needs a security review" in out) == (1, True)
    assert not (change / CHANGE / "akceptacja.yaml").exists()
    built(change, capsys)
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", f"{FOUND}; {note}")
    assert (code, (change / CHANGE).is_dir()) == (1, True), out


def test_z3_closing_still_says_what_was_found(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the security note replaces the note on what the review found and what was fixed."""
    built(change, capsys)
    for note in (f"{OTHER}: accepted; {SECURITY}: tokens", f"{OTHER}: znaleziono: nic; {SECURITY}: tokens"):
        code, out = run(change, capsys, "zamknij", "logout", "--recenzja", note)
        assert (code, "--recenzja is" in out) == (1, True), note


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("**Klasa**: Z2", 0),
        ("- **Klasa zmiany:** Z1: no behaviour", 0),
        ("**Klasa**: Z2 - a table is added", 0),
        ("**Klasa**: Z2\n\nThe change goes without Z3 triggers.", 0),
        ("## Klasa i ryzyko\n\n**Klasa**: Z2", 0),
        ("**Klasa**: Z2/Z3", 1),
        ("**Klasa**: Z2 -> Z3", 1),
        ("**Klasa**: Z1|Z2|Z3", 1),
        ("**Klasa**: Z2 (Z3: data migration)", 1),
        ("**Klasa**: Z2\n\nKlasa ryzyka: Z3", 1),
        ("**Klasa**: Z2\n\nKlasa zmiany po recenzji: Z3", 1),
        ("**Klasa**: Z2\n\n**Klasa** Z3", 1),
        ("**Klasa**: Z2\n\n__Klasa__: _Z3_", 1),
        ("**Klasa**: Z2\n\n| Klasa | Z3 |", 1),
        ("**Klasa**: Z2\n\n<!-- raised:\n**Klasa**: Z3\n-->", 1),
        ("**Klasa**: Z2\n\n```text\n**Klasa**: Z3\n```", 1),
        ("Why.", 1),
        ("Klasa zmiany: Z3, two checks are loosened", 1),
        ("**klasa** : `z3`", 1),
        ("**Klasa**: high", 1),
        ("**Klasa**: Z2\n\n**Klasa**: Z3", 1),
        ("<!--\n**Klasa**: Z2\n-->", 1),
        ("```text\n**Klasa**: Z2\n```", 1),
    ],
)
def test_unclear_class_counts_as_the_highest(
    change: Path, capsys: pytest.CaptureFixture[str], text: str, code: int
) -> None:
    """Defect: a Z3 written in another way, or a class left out, skips the security review."""
    propose(change, text)
    assert accept(change, capsys, OTHER, "no remarks")[0] == code
    assert accept(change, capsys, OTHER, SAFE)[0] == 0


@pytest.mark.parametrize(
    "who",
    [
        "claude-opus-5-5",
        "opus-5-5",
        "anthropic/opus-5.5",
        "opus5.5",
        "claude_opus_5_5",
        "claude-5-5-opus",
        "claude-opus-5-5-20261101",
        "claude-opus-5-5@2026-11-01",
        "claude-opus-5-5-2026.11.01",
        "claude-opus-5-5-latest",
        "claude-opus-5-5[1m]",
        "claude-opus-5-5-1m",
        "claude-opus-5-5-high",
        "us.anthropic.claude-opus-5-5-v1:0",
        "claude-opus-5-5/reviewer",
        "claude/opus/5.5",
        "model:claude-opus-5-5",
        "claude\u2011opus\u20115\u20115",
        "claude-op\u200bus-5-5",
        "\uff43laude-opus-5-5",
        "claude-\u043epus-5-5",
        "Claude Opus 5.5",
        "opus",
        "claude",
        "Claude 5.5",
        "a fresh session of opus",
        "anthropic/claude-sonnet-5-5+anthropic/claude-opus-5-5",
    ],
)
def test_the_authors_model_under_another_name(change: Path, capsys: pytest.CaptureFixture[str], who: str) -> None:
    """Defect: N4 - the author's model accepts her own change because its name is written in another way."""
    code, out = accept(change, capsys, who, SAFE)
    assert (code, "author's model" in out) == (1, True)
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_unclear_name_is_not_called_the_authors(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: another model named in part is refused as if it were the author's, so nobody knows what to correct."""
    code, out = accept(change, capsys, "Claude Sonnet 5.5", SAFE)
    assert (code, "names the author's model" in out, "<provider>/<model>" in out) == (1, False, True)


def test_z3_in_the_class_line_says_what_to_correct(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a Z2 change that mentions Z3 in its class line is refused with no hint which line did it."""
    propose(change, "**Klasa**: Z2 (not Z3, no data is touched)")
    assert "Z2 (not Z3, no data is touched)" in accept(change, capsys, OTHER, "no remarks")[1]


@pytest.mark.parametrize(
    "result", ["1. roles checked in the API", "- **tokens** checked, <5 s", "brak sekret\u00f3w w logach"]
)
def test_real_security_notes_pass(change: Path, capsys: pytest.CaptureFixture[str], result: str) -> None:
    """Defect: a real result that starts with a number, formatting or a common word is refused as empty."""
    assert accept(change, capsys, OTHER, f"{SECURITY}: {result}")[0] == 0


@pytest.mark.parametrize("who", [AUTHOR, "opus-5-5", "Claude Opus 5.5"])
def test_the_author_does_not_review_her_diff(change: Path, capsys: pytest.CaptureFixture[str], who: str) -> None:
    """Defect: the author's model writes the review of the whole diff and closes her own change."""
    built(change, capsys)
    result = f"znaleziono: nic; sprawdzono: the diff; {SECURITY}: tokens, no findings"
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", f"{who}: {result}")
    assert (code, "--recenzja" in out, "author's model" in out) == (1, True, True)
    assert (change / CHANGE).is_dir()
    code, out = run(change, capsys, "zamknij", "logout", "--recenzja", f"Owner: {result}")
    assert code == 0, out


def test_closing_without_an_author_line_has_a_way_out(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an older change with no `Autorka:` line cannot be closed, or only by accepting it again."""
    built(change, capsys)
    review = ("zamknij", "logout", "--recenzja", f"{FOUND}; {SECURITY}: tokens, no findings")
    (change / CHANGE / "stan.md").unlink()
    code, out = run(change, capsys, *review)
    assert (code, "add `Autorka: <provider>/<model>` to stan.md" in out) == (1, True)
    write_file(change, CHANGE + "stan.md", f"Autorka: {AUTHOR}\n")
    code, out = run(change, capsys, *review)
    assert code == 0, out


@pytest.mark.parametrize(
    ("author", "who"),
    [
        (AUTHOR, OTHER),
        (AUTHOR, "Claude (anthropic/claude-sonnet-5-5, fresh session, 2026-12-30)"),
        (AUTHOR, "claude-opus-5-6"),
        (AUTHOR, "claude-opus-5"),
        ("claude-opus-5", "claude-opus-5-5"),
        (AUTHOR, "google/gemini-4-neon-high"),
        (AUTHOR, "w\u0142a\u015bciciel (Jan), after a review by anthropic/claude-fable-5-2"),
        ("google/gemini-4-pro", "google/gemini-4-neon-high"),
        ("openai/gpt-5-codex", OTHER),
    ],
)
def test_another_model_is_accepted(author: str, who: str) -> None:
    """Defect: a really different model, of the same provider too, is refused, so nobody can review the change."""
    assert not names_model(who, author)


@pytest.mark.parametrize("author", ["anthropic/opus-5-5", "bedrock/us.anthropic.claude-opus-5-5-v1:0", "opus"])
def test_a_short_author_line_does_not_hide_the_model(author: str) -> None:
    """Defect: the author's own line is shortened, so her full model name reads as another model."""
    assert names_model(AUTHOR, author)
    assert not names_model(OTHER, author)
