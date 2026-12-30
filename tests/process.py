"""Helpers for the process tests (U9 separation, the N table): a change, `masz check`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import OWNER, commit, requirement, write_file

from maszynownia.cli import main

CHANGE = "openspec/changes/logout/"
DELTA = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")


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
    write_file(root, CHANGE + "proposal.md", f"# Logout\n\n**Klasa**: {klass}\n{OWNER}")
    write_file(root, CHANGE + "stan.md", f"# Stan\n\nAutorka: `{author}`\n")
    write_file(root, CHANGE + "specs/auth/spec.md", DELTA)
    write_file(root, CHANGE + "tasks.md", "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n")
    commit(root)
    return root


def accept(
    root: Path, capsys: pytest.CaptureFixture[str], kto: str, dowod: str = "review: ok", stage: str = "spec"
) -> tuple[int, str]:
    return run(root, capsys, "akceptuj", "logout", "--etap", stage, "--kto", kto, "--dowod", dowod)
