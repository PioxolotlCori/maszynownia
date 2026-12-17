"""Describing existing behaviour (ADR 0013): U8 keeps a description change free of code and of unproven requirements,
L5 keeps uncertainty out of the main spec."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from conftest import commit, git, python_test, requirement, spec, write_file

from maszynownia.cli import main

CHANGE = "openspec/changes/opisz-auth/"
DELTA = CHANGE + "specs/auth/spec.md"
MAIN = "openspec/specs/auth/spec.md"
PROPOSAL = "# Opis auth\n\n**Typ**: stan zastany\n\nBez zmiany zachowania.\n"
ORIGIN = "**Status**: zastane\n**Pochodzenie**: [z testu] tests/test_login.py::test_login; [z kodu] src/auth.py:1-2\n\n"
EVIDENCE = "1582896817035550832: „accepted as the existing state”, 2026-12-17"


def described(rid: str, name: str, scenario: str, origin: str = ORIGIN) -> str:
    """A requirement block of a description change: ID, then status and origin, then the scenario."""
    block = requirement(rid, name, scenario)
    return block.replace(f"**ID**: {rid}\n\n", f"**ID**: {rid}\n{origin}", 1)


def check(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> list[tuple[str, str, str]]:
    code = main(["check", "--json", "--local", "--root", str(root), *args])
    payload = json.loads(capsys.readouterr().out)
    found = [(rule["code"], f["path"], f["status"]) for rule in payload["rules"] for f in rule["findings"]]
    assert (code == 0) == (not found)
    return found


@pytest.fixture
def existing(repo: Path) -> Path:
    """A repo under the rules with code and a test, but no spec for them yet."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, "src/auth.py", "def login() -> bool:\n    return True\n")
    write_file(repo, "tests/test_login.py", "def test_login() -> None:\n    assert True\n")
    commit(repo)
    return repo


def describe(root: Path, delta: str, proposal: str = PROPOSAL) -> str:
    """Write a description change and mark the existing test; returns the base commit."""
    base = git(root, "rev-parse", "HEAD")
    write_file(root, CHANGE + "proposal.md", proposal)
    write_file(root, DELTA, "## Purpose\n\nLogin.\n\n## ADDED Requirements\n\n" + delta)
    write_file(root, "tests/test_login.py", python_test("test_login", "AUTH-001.1"))
    commit(root)
    return base


GOOD = described("AUTH-001", "Login", "AUTH-001.1 Good password")


def test_description_change_with_origin_and_no_code_passes(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a correct description change is rejected, so existing behaviour can never get a spec."""
    base = describe(existing, GOOD)
    assert check(existing, capsys, "--base", base) == []


def test_description_change_that_touches_code_fails(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a behaviour change slips in under a description change, which skips plan and build review."""
    base = describe(existing, GOOD)
    write_file(existing, "src/auth.py", "def login() -> bool:\n    return False\n")
    commit(existing)
    assert ("U8", CHANGE, "ERROR") in check(existing, capsys, "--base", base)


def test_description_change_without_status_or_origin_fails(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a requirement without evidence enters the contract as if it were proven by the existing system."""
    base = describe(existing, described("AUTH-001", "Login", "AUTH-001.1 Good password", origin=""))
    assert ("U8", DELTA, "ERROR") in check(existing, capsys, "--base", base)


def test_description_origin_must_point_at_existing_files(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a made-up evidence path passes, so the origin line proves nothing."""
    origin = "**Status**: zastane\n**Pochodzenie**: [z testu] tests/test_gone.py::test_login\n\n"
    base = describe(existing, described("AUTH-001", "Login", "AUTH-001.1 Good password", origin=origin))
    assert ("U8", DELTA, "ERROR") in check(existing, capsys, "--base", base)


def test_description_change_with_modified_section_fails(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a description change rewrites an existing requirement, which is a behaviour change in disguise."""
    base = describe(existing, GOOD + "\n## MODIFIED Requirements\n\n" + GOOD.replace("AUTH-001", "AUTH-009"))
    assert ("U8", DELTA, "ERROR") in check(existing, capsys, "--base", base)


def test_description_change_with_uncertain_label_fails_and_cannot_be_accepted(
    existing: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a suspected bug written into the delta becomes a MUST once the owner accepts the description."""
    origin = "**Status**: zastane\n**Pochodzenie**: [podejrzenie b\u0142\u0119du] src/auth.py:2\n\n"
    base = describe(existing, described("AUTH-001", "Login", "AUTH-001.1 Good password", origin=origin))
    assert ("U8", DELTA, "ERROR") in check(existing, capsys, "--base", base)
    args = ["akceptuj", "opisz-auth", "--etap", "spec", "--kto", "Owner", "--dowod", EVIDENCE]
    assert main([*args, "--root", str(existing)]) == 1
    assert "U8" in capsys.readouterr().err


def test_description_change_without_base_is_unmeasured(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: without --base the code part of U8 reads as passed although nothing was compared."""
    describe(existing, GOOD)
    assert ("U8", CHANGE, "UNMEASURED") in check(existing, capsys)


def test_accepted_description_archived_in_the_diff_passes(existing: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the whole path (describe, accept, archive into the main spec) is blocked by U5, U6, U7 or U8."""
    base = describe(existing, GOOD)
    args = ["akceptuj", "opisz-auth", "--etap", "spec", "--kto", "Owner", "--dowod", EVIDENCE]
    assert main([*args, "--root", str(existing)]) == 0
    capsys.readouterr()
    archived = "openspec/changes/archive/2026-12-17-opisz-auth/"
    (existing / archived).parent.mkdir(parents=True, exist_ok=True)
    shutil.move(existing / CHANGE, existing / archived)
    write_file(existing, MAIN, spec(GOOD))
    commit(existing)
    assert check(existing, capsys, "--base", base) == []


def test_uncertain_label_in_main_spec_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an open question or suspected bug sits in the binding contract as if it were decided."""
    write_file(repo, MAIN, spec(GOOD.replace("[z kodu]", "[do potwierdzenia]")))
    commit(repo)
    assert ("L5", MAIN, "ERROR") in check(repo, capsys)
