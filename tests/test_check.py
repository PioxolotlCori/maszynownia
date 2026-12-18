"""`masz check` layout rules: each rule catches its violation, and unmeasured never passes."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from conftest import GOOD_ADR, commit, git, write_file

from maszynownia.cli import main
from maszynownia.common import open_repo
from maszynownia.common.config import ConfigError, load_config


def check(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, list[tuple[str, str, str]]]:
    code = main(["check", "--json", "--root", str(root), *args])
    payload = json.loads(capsys.readouterr().out)
    found = [(rule["code"], f["path"], f["status"]) for rule in payload["rules"] for f in rule["findings"]]
    return code, found


def test_clean_repo_passes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a rule fires on a correct layout, so every repo is red and the gate gets ignored."""
    assert check(repo, capsys) == (0, [])


def test_l1_rejects_unlisted_docs_path(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: arbitrary files pile up in docs/ and reach the documentation generator."""
    write_file(repo, "docs/random-page.md")
    assert check(repo, capsys) == (1, [("L1", "docs/random-page.md", "ERROR")])


def test_l1_allowlist_extends_from_config(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: [layout] docs_allow is ignored, so a repo cannot declare its own docs/ paths."""
    write_file(repo, "docs/faq.md")
    write_file(repo, ".masz/config.toml", '[layout]\ndocs_allow = ["docs/faq.md"]\n')
    assert check(repo, capsys) == (0, [])


def test_l2_rejects_new_legacy_spec(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: new specs keep landing in legacy docs/specs/ instead of openspec/changes/."""
    write_file(repo, "docs/specs/001-old.md")
    base = commit(repo)
    write_file(repo, "docs/specs/002-new.md")
    assert check(repo, capsys, "--base", base) == (1, [("L2", "docs/specs/002-new.md", "ERROR")])


def test_l2_without_base_is_unmeasured_and_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a rule that could not measure reports success (not measured must never mean passed)."""
    write_file(repo, "docs/specs/001-old.md")
    assert check(repo, capsys) == (1, [("L2", "docs/specs/", "UNMEASURED")])


def test_l2_unknown_base_is_unmeasured(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a typo in --base makes every legacy file look old (or new) instead of failing loudly."""
    write_file(repo, "docs/specs/001-old.md")
    code, found = check(repo, capsys, "--base", "no-such-ref")
    assert code == 1
    assert ("L2", "docs/specs/", "UNMEASURED") in found
    assert all(status == "UNMEASURED" for _, _, status in found)


def test_l3_rejects_working_notes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: drafts and TODO lists get committed as if they were lasting documentation."""
    write_file(repo, "docs/howto/szkic-instalacji.md")
    write_file(repo, "openspec/TODO.md")
    write_file(repo, "openspec/changes/add-x/notatki.md")  # allowed: change-scoped working state
    code, found = check(repo, capsys, "--base", "HEAD")
    assert code == 1
    assert found == [("L3", "docs/howto/szkic-instalacji.md", "ERROR"), ("L3", "openspec/TODO.md", "ERROR")]


def test_l4_rejects_tracked_workspace(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: session memory under .masz/tmp/ is committed and leaks into every clone."""
    write_file(repo, ".masz/tmp/session.md")
    git(repo, "add", "-f", ".masz/tmp/session.md")
    assert check(repo, capsys) == (1, [("L4", ".masz/tmp/session.md", "ERROR")])


def test_l4_rejects_missing_ignore(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: without the .gitignore line the next `git add -A` commits the session memory."""
    write_file(repo, ".gitignore", "")
    assert check(repo, capsys) == (1, [("L4", ".gitignore", "ERROR")])


def test_l5_rejects_side_files_and_deltas(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the current contract gets mixed with notes or unmerged deltas, so it no longer says what holds."""
    write_file(repo, "openspec/specs/auth/notes.txt")
    write_file(repo, "openspec/specs/pay/spec.md", "# pay\n\n## ADDED Requirements\n")
    code, found = check(repo, capsys)
    assert code == 1
    assert found == [("L5", "openspec/specs/auth/notes.txt", "ERROR"), ("L5", "openspec/specs/pay/spec.md", "ERROR")]


def test_l6_rejects_bad_adrs(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: ADRs without a number, with a clashing number or no MADR status cannot be referenced or trusted."""
    write_file(repo, "docs/adr/0001-other.md", GOOD_ADR)
    write_file(repo, "docs/adr/0002-no-status.md", "# ADR\n")
    write_file(repo, "docs/adr/0003-bad-status.md", GOOD_ADR.replace("accepted", "maybe"))
    write_file(repo, "docs/adr/decision.md", GOOD_ADR)
    write_file(repo, "docs/adr/0004-amended.md", GOOD_ADR.replace("accepted", "amended by ADR-0005"))
    code, found = check(repo, capsys)
    assert code == 1
    assert found == [
        ("L6", "docs/adr/0001-other.md", "ERROR"),
        ("L6", "docs/adr/0002-no-status.md", "ERROR"),
        ("L6", "docs/adr/0003-bad-status.md", "ERROR"),
        ("L6", "docs/adr/decision.md", "ERROR"),
    ]


def test_outside_git_is_unmeasured(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: run outside a repository the checker sees no files and reports a clean pass."""
    code, found = check(tmp_path, capsys)
    assert code == 1
    assert [status for _, _, status in found] == ["UNMEASURED"]


def test_broken_config_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a typo in .masz/config.toml silently falls back to defaults and hides the repo's intent."""
    write_file(repo, ".masz/config.toml", "[layout]\ndocs_alow = []\n")
    assert check(repo, capsys) == (1, [("L0", ".masz/config.toml", "ERROR")])


def test_l0_rejects_removed_merge_delegation(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a leftover [klasy] delegation still reads as if the agent may merge Z3 changes without owner consent."""
    write_file(repo, ".masz/config.toml", '[klasy]\nagent_scala_k3 = ["bramki"]\n')
    assert check(repo, capsys) == (1, [("L0", ".masz/config.toml", "ERROR")])
    with pytest.raises(ConfigError, match=r"removed by ADR 0014.*never delegable"):
        load_config(repo)


@pytest.mark.parametrize("value", ["1", '"-x"', '"a..b"', '"has space"', '""', '"/main"', '"a//b"', '"main\\n"'])
def test_l0_rejects_bad_default_branch(repo: Path, capsys: pytest.CaptureFixture[str], value: str) -> None:
    """Defect: a mistyped default branch becomes a git option or a wrong base for `masz check --base`."""
    write_file(repo, ".masz/config.toml", f"[repo]\ndefault_branch = {value}\n")
    assert check(repo, capsys) == (1, [("L0", ".masz/config.toml", "ERROR")])
    with pytest.raises(ConfigError, match=r"default_branch must be a branch name"):
        load_config(repo)


def test_l5_rejects_archive_placeholder_purpose(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a new capability keeps OpenSpec's `TBD` Purpose after archiving, so the contract has no stated goal."""
    purpose = "## Purpose\n\nTBD - created by archiving change add-pay. Update Purpose after archive.\n"
    write_file(repo, "openspec/specs/pay/spec.md", f"# pay Specification\n\n{purpose}\n## Requirements\n")
    assert check(repo, capsys) == (1, [("L5", "openspec/specs/pay/spec.md", "ERROR")])


def test_git_output_is_utf8_whatever_the_locale(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Defect: on a cp1250 system git output is decoded with the locale, so a Polish spec differs from its own base."""
    letters = "\u017c\u00f3\u0142\u0107 \u0119\u015b\u0144 \u0105\u017a"  # Polish letters outside ASCII
    text = f"# auth\n\n## Requirements\n\n{letters}\n"
    write_file(repo, "openspec/specs/auth/spec.md", text)
    base = commit(repo)
    monkeypatch.setattr(subprocess, "_text_encoding", lambda: "cp1250")  # what text=True falls back to
    opened = open_repo(repo)
    assert opened.read_at(base, "openspec/specs/auth/spec.md") == opened.read("openspec/specs/auth/spec.md")
