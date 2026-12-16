"""Start and close a turn: the tree must be clean at start; at close every change must be inside the scope.

A turn that changed a file outside its scope (or any file, when read-only), or moved HEAD itself, is rejected and
nothing is committed. Otherwise `masz` commits the change; the agent never does (ADR 0008).
"""

from __future__ import annotations

import dataclasses
import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

from maszynownia.common import GitError, git, matches, open_repo
from maszynownia.turn.order import ROLES, TURN_PATH, Turn, TurnError, drop_turn, load_turn, protected, save_turn

_LISTED = 5
_STATUS = len("XY ")  # porcelain v1 entry prefix


@dataclass(frozen=True)
class Outcome:
    """Result of a turn: `committed`, `empty` (nothing changed) or `rejected` (nothing committed, turn stays open)."""

    status: str
    files: list[str]
    commit: str | None = None
    cost: str = ""
    problems: list[str] = field(default_factory=list)


def changed_files(root: Path) -> list[str]:
    """Tracked and untracked (not ignored) paths that differ from HEAD, from `git status`."""
    out = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames")
    return sorted({entry[_STATUS:] for entry in out.split("\0") if len(entry) > _STATUS})


def _head(root: Path) -> tuple[str, str]:
    try:
        head = git(root, "rev-parse", "--verify", "HEAD").strip()
    except GitError as exc:
        raise TurnError(f"no commit to start from: {exc}") from exc
    return git(root, "rev-parse", "--abbrev-ref", "HEAD").strip(), head


def _check_start(root: Path, role: str, scope: tuple[str, ...]) -> None:
    if role not in ROLES:
        raise TurnError(f"unknown role {role!r}, one of {', '.join(ROLES)}")
    if ROLES[role] and not scope:
        raise TurnError(f"{role} changes files: give the scope with --zakres <glob> (repeatable)")
    if not ROLES[role] and scope:
        raise TurnError(f"{role} only reads: its turn has an empty scope, drop --zakres")
    if load_turn(root) is not None:
        raise TurnError(f"a turn is already open ({TURN_PATH}); close it (`masz tura zamknij`) or `masz tura porzuc`")
    try:
        git(root, "check-ignore", "-q", "--no-index", TURN_PATH)
    except GitError as exc:
        raise TurnError(".gitignore does not ignore .masz/tmp/, the turn order would be committed (L4)") from exc
    dirty = changed_files(root)
    if dirty:
        listed = ", ".join(dirty[:_LISTED]) + (", ..." if len(dirty) > _LISTED else "")
        raise TurnError(f"the tree is not clean ({listed}); commit or stash it first, a turn starts from HEAD")


def start(where: Path, order: Turn) -> Turn:
    """Open the turn described by `order` (its branch, head and start time are filled in here)."""
    root = open_repo(where).root
    _check_start(root, order.role, order.scope)
    branch, head = _head(root)
    now = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    turn = dataclasses.replace(order, branch=branch, head=head, started=now)
    save_turn(root, turn)
    return turn


def outside(turn: Turn, files: list[str]) -> list[str]:
    """Problems with the changed files: each file outside the scope, with the reason."""
    problems = []
    for path in files:
        if turn.read_only:
            problems.append(f"{path} (read-only turn of {turn.role}: no file may change)")
        elif matches(path, protected(turn.role)):
            problems.append(f"{path} (accepted change artifact: outside every turn's scope, ADR 0008)")
        elif not matches(path, turn.scope):
            problems.append(f"{path} (not in the scope {', '.join(turn.scope)})")
    return problems


def _moved(root: Path, turn: Turn) -> list[str]:
    branch, head = _head(root)
    if (branch, head) == (turn.branch, turn.head):
        return []
    return [
        f"HEAD moved from {turn.branch}@{turn.head[:12]} to {branch}@{head[:12]}: the agent committed or switched "
        "branches itself, but masz commits a turn; undo it (e.g. `git reset --soft <base>`) and close again"
    ]


def close(where: Path, message: str, cost: str) -> Outcome:
    """Commit the turn's change, or reject it (TurnError without an open turn or without a message to commit)."""
    root = open_repo(where).root
    turn = load_turn(root)
    if turn is None:
        raise TurnError("no open turn; start one with `masz tura start` before the agent works")
    files = changed_files(root)
    problems = _moved(root, turn) + outside(turn, files)
    if problems:
        return Outcome("rejected", files, None, cost, problems)
    if not files:
        drop_turn(root)
        return Outcome("empty", files, None, cost)
    if not message.strip():
        raise TurnError('the turn changed files; give the commit message: masz tura zamknij -m "<message>"')
    git(root, "--literal-pathspecs", "add", "-A", "--", *files)
    git(root, "commit", "-q", "-m", message)
    drop_turn(root)
    return Outcome("committed", files, git(root, "rev-parse", "HEAD").strip(), cost)


def abandon(where: Path) -> tuple[Turn, list[str]]:
    """Drop the open turn without committing; the tree is left as it is (its changed files are returned)."""
    root = open_repo(where).root
    turn = load_turn(root)
    if turn is None:
        raise TurnError("no open turn to drop")
    drop_turn(root)
    return turn, changed_files(root)


# `git commit`, `git -C x commit`, ...: best effort, the close step catches a moved HEAD anyway.
_GIT_COMMIT = re.compile(r"(?:^|[\s;&|(])git(?:\s+-[-\w.]+(?:[ =][^\s;&|]+)?)*\s+commit\b")


def commit_guard(payload: dict[str, object]) -> str | None:
    """Hook H3: no `git commit` through the Bash tool while a turn is open in the repo of `cwd`."""
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    cwd = payload.get("cwd")
    if payload.get("tool_name") != "Bash" or not isinstance(command, str) or not _GIT_COMMIT.search(command):
        return None
    try:
        root = open_repo(Path(cwd if isinstance(cwd, str) else ".")).root
        open_turn = load_turn(root)
    except (GitError, TurnError):
        return None
    if open_turn is None:
        return None
    return (
        f"H3: a turn of {open_turn.role} is open; masz commits it after checking the scope. "
        'Finish the work and let the main session run `masz tura zamknij -m "<message>"`.'
    )
