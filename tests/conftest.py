"""A throwaway git repository laid out like a maszynownia-managed repo."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

GOOD_ADR = "---\nstatus: accepted\ndate: 2026-12-14\n---\n\n# ADR\n"


def git(root: Path, *args: str) -> str:
    executable = shutil.which("git")
    assert executable is not None
    done = subprocess.run([executable, "-C", str(root), *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A committed, clean repo that passes every layout rule."""
    git(tmp_path, "init", "-q", "-b", "master")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "test")
    files = {
        ".gitignore": ".masz/tmp/\n",
        "docs/README.md": "# Docs\n",
        "docs/adr/0001-layout.md": GOOD_ADR,
        "openspec/specs/auth/spec.md": "# auth\n\n## Requirements\n",
    }
    for name, text in files.items():
        write_file(tmp_path, name, text)
    commit(tmp_path)
    return tmp_path


# Lines every proposal needs before it is accepted (ADR 0020).
OWNER = "\n**W\u0142a\u015bciciel**: bez pyta\u0144: the brief says it\n\n**Podgl\u0105d**: nie dotyczy: no page\n"


def write_file(root: Path, name: str, text: str = "x\n") -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(root: Path) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "state")
    return git(root, "rev-parse", "HEAD")


# The marker is assembled so that this repository's own tests carry no real marker (U3 runs on them too).
MARK = "spec" + ":"


def spec(*requirements: str) -> str:
    """A main spec of capability `auth` with the given requirement blocks."""
    return "# auth Specification\n\n## Purpose\n\nLogin.\n\n## Requirements\n\n" + "\n".join(requirements)


def requirement(rid: str | None, name: str, *scenarios: str) -> str:
    id_line = f"**ID**: {rid}\n\n" if rid else ""
    body = "".join(f"#### Scenario: {title}\n\n- **WHEN** x\n- **THEN** y\n\n" for title in scenarios)
    return f"### Requirement: {name}\n\n{id_line}The system MUST do {name}.\n\n{body}"


def python_test(name: str, sid: str) -> str:
    return f'def {name}() -> None:\n    """Defect: x. {MARK} {sid}"""\n    assert True\n'


def junit(*cases: tuple[str, str, str]) -> str:
    """JUnit XML with (classname, name, outcome) cases; outcome is passed, skipped or failed."""
    body = {"passed": "", "skipped": '<skipped message="s"/>', "failed": '<failure message="f"/>'}
    rows = "".join(f'<testcase classname="{c}" name="{n}">{body[o]}</testcase>' for c, n, o in cases)
    return f'<?xml version="1.0"?><testsuites><testsuite name="pytest">{rows}</testsuite></testsuites>'
