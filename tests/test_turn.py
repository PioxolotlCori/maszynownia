"""`masz tura`: the agent's turn is committed by masz only when every changed file is inside the scope (ADR 0008)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from conftest import git, write_file

from maszynownia.cli import main


def tura(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main(["tura", *args, "--root", str(root)])
    out = capsys.readouterr()
    return code, out.out + out.err


def build_turn(root: Path, capsys: pytest.CaptureFixture[str], *scope: str) -> None:
    args = [arg for glob in scope for arg in ("--zakres", glob)]
    assert tura(root, capsys, "start", "--rola", "wykonawczyni", "--zmiana", "logout", *args)[0] == 0


def test_change_inside_scope_is_committed_by_masz(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a turn that stayed in its scope is not committed, or the commit takes files the turn did not change."""
    base = git(repo, "rev-parse", "HEAD")
    build_turn(repo, capsys, "src/auth/**", "tests/**")
    write_file(repo, "src/auth/logout.py", "x = 1\n")
    write_file(repo, "tests/test_logout.py", "y = 1\n")
    code, out = tura(repo, capsys, "zamknij", "-m", "feat: logout", "--json")
    result = json.loads(out)
    assert (code, result["status"]) == (0, "committed")
    assert git(repo, "rev-parse", "HEAD") == result["commit"] != base
    assert git(repo, "show", "--name-only", "--format=", "HEAD").split() == [
        "src/auth/logout.py",
        "tests/test_logout.py",
    ]
    assert git(repo, "status", "--porcelain") == ""
    assert not (repo / ".masz/tmp/tura.json").exists()


def test_file_outside_scope_rejects_the_turn(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the agent changes a file outside its order (or an accepted artifact) and it is committed anyway."""
    base = git(repo, "rev-parse", "HEAD")
    build_turn(repo, capsys, "src/**", "openspec/**")
    write_file(repo, "src/app.py", "x = 1\n")
    write_file(repo, "docs/README.md", "# Docs changed\n")
    write_file(repo, "openspec/changes/logout/proposal.md", "# Logout, widened\n")
    code, out = tura(repo, capsys, "zamknij", "-m", "feat: x")
    assert code == 1
    assert "REJECTED" in out and "docs/README.md (not in the scope" in out
    assert "openspec/changes/logout/proposal.md (accepted change artifact" in out
    assert "src/app.py (" not in out
    assert git(repo, "rev-parse", "HEAD") == base
    assert (repo / ".masz/tmp/tura.json").exists()


def test_read_only_turn_with_a_change_is_rejected(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a reviewer or verifier edits the tree and the change slips into the build unnoticed."""
    assert tura(repo, capsys, "start", "--rola", "recenzentka-jakosci", "--zakres", "src/**")[0] == 1
    assert tura(repo, capsys, "start", "--rola", "weryfikatorka-zgodnosci")[0] == 0
    write_file(repo, "tests/test_new.py", "assert True\n")
    code, out = tura(repo, capsys, "zamknij")
    assert code == 1
    assert "tests/test_new.py (read-only turn" in out
    (repo / "tests/test_new.py").unlink()
    assert tura(repo, capsys, "zamknij") == (0, "masz tura: closed, nothing changed, nothing committed\n")


def test_agent_commit_rejects_the_turn(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the agent commits by itself, so the scope check sees a clean tree and passes a change it never saw."""
    build_turn(repo, capsys, "src/**")
    write_file(repo, "docs/README.md", "# Docs changed\n")
    git(repo, "commit", "-q", "-am", "agent commit")
    code, out = tura(repo, capsys, "zamknij", "-m", "feat: x")
    assert code == 1
    assert "HEAD moved" in out


def test_close_without_open_turn_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: closing with no recorded order commits whatever is in the tree, with no scope to check against."""
    write_file(repo, "src/app.py", "x = 1\n")
    code, out = tura(repo, capsys, "zamknij", "-m", "feat: x")
    assert code == 1
    assert "no open turn" in out
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == "?? src/app.py"


def test_start_needs_a_clean_tree(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: changes made before the turn are later committed as if the agent had made them inside its scope."""
    write_file(repo, "src/app.py", "x = 1\n")
    code, out = tura(repo, capsys, "start", "--rola", "wykonawczyni", "--zakres", "src/**")
    assert code == 1
    assert "not clean" in out


def test_h3_blocks_git_commit_during_a_turn(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Defect: the agent commits its own work during a turn instead of leaving the commit to masz."""
    payload = {"tool_name": "Bash", "tool_input": {"command": "git add -A && git commit -m x"}, "cwd": str(repo)}

    def hook() -> str:
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
        assert main(["hook", "pre-tool-use"]) == 0
        return capsys.readouterr().out

    assert hook() == ""
    build_turn(repo, capsys, "src/**")
    assert json.loads(hook())["hookSpecificOutput"]["permissionDecisionReason"].startswith("H3")


def test_analyst_turn_writes_the_proposal_but_not_the_acceptance(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the analyst cannot write the proposal she is run for, or her turn may write the acceptance file."""
    scope = ("--zakres", "openspec/changes/logout/**")
    assert tura(repo, capsys, "start", "--rola", "analityczka", "--zmiana", "logout", *scope)[0] == 0
    write_file(repo, "openspec/changes/logout/proposal.md", "# Logout\n")
    write_file(repo, "openspec/changes/logout/specs/auth/spec.md", "## ADDED Requirements\n")
    write_file(repo, "openspec/changes/logout/akceptacja.yaml", "spec:\n")
    code, out = tura(repo, capsys, "zamknij", "-m", "docs: logout proposal")
    assert code == 1
    assert "openspec/changes/logout/akceptacja.yaml (accepted change artifact" in out
    assert "proposal.md (" not in out and "spec.md (" not in out
    (repo / "openspec/changes/logout/akceptacja.yaml").unlink()
    assert tura(repo, capsys, "zamknij", "-m", "docs: logout proposal")[0] == 0
