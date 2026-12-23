"""ADR 0015: a substitute review by the author's provider, only after a failed attempt and with a backlog entry."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from conftest import commit, write_file
from process import CHANGE, accept_on_verdict, make_change, messages, verdict

from maszynownia.trace.provenance import _backlog_names
from maszynownia.trace.verdict import ACCEPTED

AUTHOR = "anthropic/claude-opus-5-5"
ATTEMPT = "- proba: 2026-12-19 agy: quota exhausted"


def substitute(root: Path, *extra: str, model: str = "claude-sonnet-5-5", sections: str = "") -> None:
    verdict(
        root,
        "- dostawca: anthropic",
        f"- model: {model}",
        "- data: 2026-12-19",
        f"- autorka: {AUTHOR}",
        f"- decyzja: {ACCEPTED}",
        "- niezaleznosc: zastepcza",
        *extra,
        sections=sections,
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
    assert code == 1 and "another line" in out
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
    """Defect: a substitute review accepts a Z3 change (even with a security review), or the backlog line is dropped."""
    make_change(repo, klass="Z3", author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    security = "## Bezpiecze\u0144stwo\n\n- sekrety: token only in an environment variable\n"
    substitute(repo, ATTEMPT, f"- bezpieczenstwo: {ACCEPTED}", sections=security)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "never accepts it" in out and "ADR 0017" in out
    make_change(repo, author=AUTHOR)
    substitute(repo, ATTEMPT)
    assert accept_on_verdict(repo, capsys)[0] == 0
    base = commit(repo)
    write_file(repo, ".masz/zalegle-recenzje.md", "# Backlog\n")
    found = messages(repo, capsys, "--base", base).get("U5", [])
    assert any("zalegle-recenzje" in line for line in found)


def test_u5_refuses_a_substitute_acceptance_once_the_change_is_z3(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a Z2 change accepted on a substitute review is raised to Z3 later and the acceptance still counts."""
    make_change(repo, author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    substitute(repo, ATTEMPT)
    assert accept_on_verdict(repo, capsys)[0] == 0
    base = commit(repo)
    write_file(repo, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z3\n")
    found = messages(repo, capsys, "--base", base).get("U5", [])
    assert any("never accepts it" in line for line in found)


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


def test_author_model_in_another_spelling_is_not_another_model(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the author's model passes as another one with a prefix, a tag, a date, dots or an unknown name."""
    make_change(repo, author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout: spec, 2026-12-19\n")
    for model in (
        "anthropic/claude-opus-5-5",
        "claude-opus-5-5:latest",
        "claude-opus-5-5-20261219",
        "claude-opus-5.5",
        "opus-5-5",
        "opus-5-5-20261219",
        "other",
        "anthropic",
        "anthropic.opus-5-5",
        "us.anthropic.opus-5-5",
        "foo.claude",
        "claude",
        "claude-20261219",
        "claude-opus-4-1",
    ):
        substitute(repo, ATTEMPT, model=model)
        assert accept_on_verdict(repo, capsys)[0] == 1, model
    substitute(repo, ATTEMPT)
    assert accept_on_verdict(repo, capsys)[0] == 0


def test_attempt_must_name_tool_and_error(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `proba` with only a date, a tool without an error or no separator records no failed attempt."""
    make_change(repo, author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    for attempt in ("2026-12-19x", "2026-12-19 agy", "2026-12-19 :", "2026-12-19 none", "2026-12-19 agy:"):
        substitute(repo, f"- proba: {attempt}")
        code, out = accept_on_verdict(repo, capsys)
        assert code == 1 and "proba" in out, attempt


@pytest.mark.parametrize(
    "text",
    [
        "<!--\n- logout\n-->\n",
        "# Backlog\n\n## Done\n\n- logout (reviewed)\n",
        "~~~~\n```\n- logout\n```\n~~~~\n",
        "````\n- logout\n```\n````\n",
        "```\n<!--\n```\n## Done\n-->\n```\n- logout\n",
        "<!-- reviewed -->- logout\n",
        "<!--\n- logout\n",
        " ## Done\n- logout\n",
        "~~~\n\t~~~\n- logout\n~~~\n",
        "<!-- done --> <!--\n- logout\n<!-- -->\n",
    ],
)
def test_backlog_entry_hidden_or_closed_does_not_count(
    repo: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    """Defect: an entry in a comment, under a later section or inside a nested fence counts as an open backlog item."""
    make_change(repo, author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", text)
    substitute(repo, ATTEMPT)
    code, out = accept_on_verdict(repo, capsys)
    assert code == 1 and "zalegle-recenzje" in out


def test_author_without_a_line_word_or_chatgpt_brand_cannot_be_told_apart(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: an author model without a line word (`gpt-5`) or a `chatgpt` reviewer passes as another line."""
    make_change(repo, author="openai/gpt-5")
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    for model in ("gpt-5-high", "chatgpt-4o-latest"):
        verdict(
            repo,
            "- dostawca: openai",
            f"- model: {model}",
            "- data: 2026-12-19",
            "- autorka: openai/gpt-5",
            f"- decyzja: {ACCEPTED}",
            "- niezaleznosc: zastepcza",
            ATTEMPT,
        )
        assert accept_on_verdict(repo, capsys)[0] == 1, model


def _archive_accepted_substitute(repo: Path, capsys: pytest.CaptureFixture[str], backlog_text: str | None) -> list[str]:
    """A substitute-accepted change moved to the archive; the U5 findings about the backlog line."""
    make_change(repo, author=AUTHOR)
    write_file(repo, ".masz/zalegle-recenzje.md", "- logout\n")
    substitute(repo, ATTEMPT)
    assert accept_on_verdict(repo, capsys)[0] == 0
    commit(repo)
    shutil.move(repo / CHANGE.rstrip("/"), repo / "openspec/changes/archive/2026-12-23-logout")
    if backlog_text is None:
        (repo / ".masz/zalegle-recenzje.md").unlink()
    else:
        write_file(repo, ".masz/zalegle-recenzje.md", backlog_text)
    found = messages(repo, capsys, "--base", "HEAD").get("U5", [])
    return [line for line in found if "zalegle-recenzje" in line]


@pytest.mark.parametrize(
    "text", ["- logout\n", "- archive/2026-12-23-logout\n", "- 2026-12-23-logout\n", "- `logout`\n"]
)
def test_archived_substitute_change_passes_with_its_backlog_line(
    repo: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    """Defect: U6 demands archiving before merge, U5 a line the archived ID (`archive/<date>-<name>`) never matched."""
    assert _archive_accepted_substitute(repo, capsys, text) == []


@pytest.mark.parametrize(
    "text",
    [
        None,
        "# Backlog\n",
        "- archive/../logout\n",
        "- archive/a/logout\n",
        "- archive/archive/2026-12-23-logout\n",
        "- ../logout\n",
        "- archive/2026-12-23-other\n",
        "- archive/\n",
    ],
)
def test_archived_substitute_change_needs_a_valid_backlog_line(
    repo: Path, capsys: pytest.CaptureFixture[str], text: str | None
) -> None:
    """Defect: no line, or a malformed ID (path climbing, several segments), counts as the change's backlog line."""
    assert _archive_accepted_substitute(repo, capsys, text)


def test_only_a_leading_archive_date_is_dropped_from_the_name() -> None:
    """Defect: a date inside the name was dropped, so `- release-notes` covered `archive/release-2026-12-23-notes`."""
    assert _backlog_names("archive/release-2026-12-23-notes") == {
        "archive/release-2026-12-23-notes",
        "release-2026-12-23-notes",
    }
    assert _backlog_names("archive/2026-12-23-logout") == {"archive/2026-12-23-logout", "2026-12-23-logout", "logout"}
    assert _backlog_names("logout") == {"logout"}
