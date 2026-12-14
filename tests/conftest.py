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


def write_file(root: Path, name: str, text: str = "x\n") -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(root: Path) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "state")
    return git(root, "rev-parse", "HEAD")
