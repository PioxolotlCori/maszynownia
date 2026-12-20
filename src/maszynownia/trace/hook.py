"""Agent hook PreToolUse: H1 no self-acceptance, H2 no edits of accepted files or verdicts (ADR 0006, 0014).

Hooks only refuse.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from maszynownia.common import GitError, open_repo
from maszynownia.trace.accept import STAGE_SESSION_ENV, stage_session
from maszynownia.trace.acceptance import (
    ACCEPTANCE,
    AcceptanceError,
    change_dir,
    checksum,
    read_acceptance,
    stage_of,
)
from maszynownia.trace.specs import CHANGES_DIR, change_of
from maszynownia.trace.verdict import is_verdict

# `masz akceptuj`, `uvx ... masz akceptuj`, `python -m maszynownia akceptuj`, on any line of the command.
_SELF_ACCEPT = re.compile(r"\bmasz(?:ynownia)?\b[^\n]*\bakceptuj\b")
# Best effort: a shell command that names akceptacja.yaml or a verdict file and could write it (redirect or a writing
# program).
# git commands that write the working tree count too: the subcommand right after `git` and its global options (as
# _GIT_COMMIT in turn/close.py), so `git diff --merge-base` or a change named `reset-password` is not a write.
_SHELL_WRITE = re.compile(
    r">|\b(?:tee|sed|mv|cp|rm|ln|dd|truncate|perl|python\d*(?:\.\d+)?)\b"
    r"|(?:^|[\s;&|(])git(?:\s+-[-\w.]+(?:[ =][^\s;&|]+)?)*\s+"
    r"(?:checkout|restore|apply|am|cherry-pick|stash|reset|revert|merge|rebase|pull|switch|clean)\b"
)
_ACCEPTANCE_NAME = re.compile(re.escape(ACCEPTANCE), re.IGNORECASE)
# Clearing the stage session marker that makes `masz akceptuj` refuse (unset, env -u, empty assignment).
_STAGE_ENV_CLEAR = re.compile(
    rf"\bunset\b[^\n;&|]*\b{STAGE_SESSION_ENV}\b|-u\s*{STAGE_SESSION_ENV}\b|\b{STAGE_SESSION_ENV}=(?:\s|$|[;&|]|''|\"\")"
)
# Any `werdykt-` name in any case: covers globs (`werdykt-*.md`) and case variants, not `werdykty.md`.
_VERDICT_NAME = re.compile(r"werdykt-", re.IGNORECASE)
WRITE_TOOLS = ("Edit", "MultiEdit", "Write", "NotebookEdit")
_RECORDED_OUTSIDE = (
    "the orchestrator records acceptances outside the stage session, from an other-provider verdict (at Z3 with a "
    "security review) or the owner's answer (`masz akceptuj ... --dowod`, ADR 0006, 0014, 0017)"
)


def _h1(command: str) -> str | None:
    if _SELF_ACCEPT.search(command):
        return (
            f"H1: an agent never accepts; {_RECORDED_OUTSIDE}. End your stage with a request for an other-provider "
            "review and acceptance. Ask the owner a [D3] question about the acceptance only for customer production; "
            "a step that needs the owner's password, account or admin rights is a separate request for that step "
            "alone, not for the acceptance."
        )
    if _STAGE_ENV_CLEAR.search(command):
        return f"H1: {STAGE_SESSION_ENV} marks this stage session; clearing it is refused."
    if _ACCEPTANCE_NAME.search(command) and _SHELL_WRITE.search(command):
        return f"H1: akceptacja.yaml is written only by `masz akceptuj`; {_RECORDED_OUTSIDE}. Read it with cat."
    if stage_session() is not None and _VERDICT_NAME.search(command) and _SHELL_WRITE.search(command):
        return "H1: a verdict file is written by the orchestrator from the reviewer's answer, never in a stage session."
    return None


def _apply_edit(text: str, old: object, new: object, replace_all: object) -> str | None:
    if not isinstance(old, str) or not isinstance(new, str) or old not in text:
        return None
    return text.replace(old, new) if replace_all is True else text.replace(old, new, 1)


def _after(tool: str, tool_input: dict[str, object], current: str) -> str | None:
    """The file content after the tool runs, None when it cannot be predicted."""
    if tool == "Write":
        content = tool_input.get("content")
        return content if isinstance(content, str) else None
    if tool == "Edit":
        return _apply_edit(
            current, tool_input.get("old_string"), tool_input.get("new_string"), tool_input.get("replace_all")
        )
    if tool == "MultiEdit":
        edits = tool_input.get("edits")
        text: str | None = current
        for edit in edits if isinstance(edits, list) else [None]:
            if text is None or not isinstance(edit, dict):
                return None
            text = _apply_edit(text, edit.get("old_string"), edit.get("new_string"), edit.get("replace_all"))
        return text
    return None


def _repo_path(target: Path) -> tuple[Path, str] | None:
    probe = target.parent
    while not probe.is_dir() and probe != probe.parent:
        probe = probe.parent
    try:
        repo = open_repo(probe)
    except GitError:
        return None
    rel = os.path.relpath(os.path.realpath(target), os.path.realpath(repo.root))
    return (repo.root, Path(rel).as_posix()) if not rel.startswith("..") else None


def _target(tool_input: dict[str, object], cwd: str) -> tuple[Path, str, str] | None:
    """(repo root, repo-relative path, change ID) of a file inside an active change, else None."""
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(raw, str) or not raw:
        return None
    located = _repo_path(Path(cwd, raw))
    if located is None:
        return None
    rel = located[1]
    # Case-insensitive file systems: `OpenSpec/changes/<id>/...` is the same file (consistent with is_protected).
    canonical = CHANGES_DIR + rel[len(CHANGES_DIR) :] if rel.lower().startswith(CHANGES_DIR) else rel
    change = change_of(canonical)
    return (located[0], rel, change) if change is not None else None


def _written_elsewhere(name: str) -> str | None:
    """Files of a change that no agent edits: the acceptance file always, a verdict inside a stage session."""
    if name.lower() == ACCEPTANCE:
        return f"H2: akceptacja.yaml is written only by `masz akceptuj`; {_RECORDED_OUTSIDE}."
    if is_verdict(name) and stage_session() is not None:
        return f"H2: {name} is written by the orchestrator from the reviewer's answer, never in a stage session."
    return None


def _h2(tool: str, tool_input: dict[str, object], cwd: str) -> str | None:
    target = _target(tool_input, cwd)
    if target is None:
        return None
    root, rel, change = target
    name = rel[len(change_dir(change)) :]  # the prefix may differ in letter case only
    if reason := _written_elsewhere(name):
        return reason
    stage = stage_of(name)
    repo = open_repo(root)
    try:
        entries = read_acceptance(repo, change)
    except AcceptanceError as exc:
        return f"H2: {change_dir(change)}{ACCEPTANCE} is unreadable ({exc}); refusing edits of accepted files."
    if stage is None or not entries or stage not in entries:
        return None
    accepted = entries[stage].sha256.get(name)
    current = repo.read(rel) if (root / rel).is_file() else ""
    after = _after(tool, tool_input, current)
    if accepted is not None and after is not None and checksum(name, after) == accepted:
        return None  # e.g. ticking a box in tasks.md: the accepted content stays the same
    return (
        f"H2: {rel} is covered by the `{stage}` acceptance of change {change!r} ({entries[stage].kto}). "
        "Changing it needs a new acceptance: stop and ask the orchestrator to withdraw it "
        f"(`masz akceptuj {change} --etap {stage} --wycofaj`), then edit, then a new verdict (at Z3 with a security "
        "review; the owner's answer only for customer production)."
    )


def pre_tool_use(payload: dict[str, object]) -> str | None:
    """The reason to deny the tool call, None to let it through."""
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    if tool == "Bash":
        command = tool_input.get("command")
        return _h1(command) if isinstance(command, str) else None
    if tool in WRITE_TOOLS:
        cwd = payload.get("cwd")
        return _h2(str(tool), tool_input, cwd if isinstance(cwd, str) else os.getcwd())
    return None
