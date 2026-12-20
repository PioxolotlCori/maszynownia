"""Helpers for the process tests (N4 provenance, U9 separation, the N table): a change, a verdict, `masz check`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit, requirement, write_file

from maszynownia.cli import main
from maszynownia.trace.acceptance import checksum
from maszynownia.trace.verdict import ACCEPTED

CHANGE = "openspec/changes/logout/"
DELTA = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")
SPEC_FILES = ("proposal.md", "specs/auth/spec.md")


def run(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main([*args, "--root", str(root)])
    out = capsys.readouterr()
    return code, out.out + out.err


def messages(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> dict[str, list[str]]:
    """Rule code -> `path: message` (status) of its findings; the exit code must agree: 1 exactly when any finding."""
    code, out = run(root, capsys, "check", "--json", *args)
    payload = json.loads(out)
    assert (code == 0) == payload["ok"]
    found: dict[str, list[str]] = {}
    for rule in payload["rules"]:
        for finding in rule["findings"]:
            line = f"{finding['path']}: {finding['message']} ({finding['status']})"
            found.setdefault(rule["code"], []).append(line)
    assert (code == 1) == bool(found)
    return found


def make_change(root: Path, klass: str = "Z2", author: str = "anthropic/claude-opus-5-5") -> Path:
    """A change by `author` with proposal, delta and tasks, committed, nothing accepted yet."""
    write_file(root, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(root, CHANGE + "proposal.md", f"# Logout\n\n**Klasa**: {klass}\n")
    write_file(root, CHANGE + "stan.md", f"# Stan\n\nAutorka: `{author}`\n")
    write_file(root, CHANGE + "specs/auth/spec.md", DELTA)
    write_file(root, CHANGE + "tasks.md", "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n")
    commit(root)
    return root


def verdict(
    root: Path,
    *fields: str,
    reviewer: str = "google",
    model: str = "gemini-4",
    author: str = "anthropic/claude-opus-5-5",
    sections: str = "",
) -> None:
    """Write werdykt-spec.md for the current spec files.

    `fields` replace the default header lines when given; `sections` is appended after the checksum table (e.g. the
    security section of a Z3 verdict).
    """
    rows = "".join(f"| {n} | {checksum(n, (root / CHANGE / n).read_text(encoding='utf-8'))} |\n" for n in SPEC_FILES)
    header = fields or (
        f"- dostawca: {reviewer}",
        f"- model: {model}",
        "- data: 2026-12-19",
        f"- autorka: {author}",
        f"- decyzja: {ACCEPTED}",
    )
    table = f"## Sumy\n\n| Plik | sha256 |\n| --- | --- |\n{rows}"
    text = "# W\n\n" + "\n".join(header) + "\n\n" + table + (f"\n{sections}" if sections else "")
    write_file(root, CHANGE + "werdykt-spec.md", text)


def accept_on_verdict(
    root: Path, capsys: pytest.CaptureFixture[str], dowod: str = "werdykt-spec.md"
) -> tuple[int, str]:
    return run(root, capsys, "akceptuj", "logout", "--etap", "spec", "--kto", "google/gemini-4", "--dowod", dowod)
