"""U9 repair check: a manifest that did not parse at the fork and the base, and was repaired alone in the PR."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from maszynownia.common import GitError, Repo, git
from maszynownia.trace.separation_toml import (
    _HISTORY,
    _SHOWN,
    _UNREADABLE,
    LINT_TABLES,
    _linked,
    _parse,
    _state,
    _strict,
    _table,
)

if TYPE_CHECKING:
    from maszynownia.trace.separation import Globs


def _broken_toml(repo: Repo, commit: str, path: str) -> bool:
    """The manifest exists in `commit`, is valid UTF-8 and is not valid TOML."""
    raw = repo.read_at(commit, path, raw=True)
    try:
        return raw is not None and _parse(_strict(raw)) is _UNREADABLE
    except UnicodeError:
        return False


def _before_the_break(repo: Repo, point: str, path: str) -> tuple[str, dict[str, object]] | None:
    """The commit that broke `path` and its first parent's table, on the first-parent line back from `point`: the first
    commit where the manifest is unreadable and its first parent has a readable one. None when there is none in reach
    (created broken, moved, no readable ancestor, or older than the limit)."""
    log = git(repo.root, "log", "--first-parent", "--topo-order", f"-n{_HISTORY}", "--format=%H %P", point, "--", path)
    for line in log.splitlines():
        commit, *parents = line.split()
        if _state(repo, commit, path) is not _UNREADABLE or not parents:
            return None
        parent = _state(repo, parents[0], path)
        if isinstance(parent, dict):
            return commit, parent
        if parent is None:
            return None
    return None


@dataclass
class Repair:
    """What the repair check needs besides the repo: the fork and the base, the first-parent line of the default branch
    (None when git cannot read it) and the manifests that were repairs by shape only (for the message)."""

    commits: tuple[str, ...]
    main: tuple[str, set[str]] | None  # the tip of the default branch and the commits of its first-parent line
    refused: list[str] = field(default_factory=list)
    reason: str = ""  # why a repair by shape was refused, when one of the conditions of the history is the cause


def _main_line(repo: Repo, ref: str, commits: tuple[str, ...], paths: Iterable[str]) -> tuple[str, set[str]] | None:
    """The tip of `ref` (the default branch) to check "main does not parse now" against, and the commits on its
    first-parent line; None when git cannot read it.

    In a run after a push (`--base` is the previous tip) HEAD is the commit that was just merged and `ref` points to it,
    so a merged repair would meet a readable tip. When HEAD lies on the main line, is not one of the compared commits
    and the manifests are as committed, the tip to check is the first parent of HEAD: main just before that merge (a
    squash too). A run for a PR never has its HEAD on the main line, so nothing changes there."""
    try:
        tip = git(repo.root, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        line = set(git(repo.root, "rev-list", "--first-parent", tip).split())
        head = git(repo.root, "rev-parse", "--verify", "HEAD^{commit}").strip()
        if head in line and head not in commits and not git(repo.root, "status", "--porcelain", "--", *sorted(paths)):
            parents = git(repo.root, "rev-list", "--parents", "-n", "1", head).split()[1:]
            tip = parents[0] if parents else tip
        return tip, line
    except GitError:
        return None


def _repair(repo: Repo, context: Repair, path: str) -> bool:
    """`path` is invalid TOML at the fork, at the base and at the tip of the default branch, valid TOML now, the fork
    lies on the main line, the three searches find the same breaking commit, and the lint tables are exactly those
    of its first parent."""
    full = repo.root / path
    if _linked(repo, path) or not full.is_file():
        return False
    try:
        current = _parse(full.read_text(encoding="utf-8", newline=""))
    except UnicodeError:
        return False
    commits = context.commits
    if not isinstance(current, dict) or not all(_broken_toml(repo, commit, path) for commit in commits):
        return False
    context.refused.append(path)
    before = _earliest_parent(repo, context, path)
    tables = LINT_TABLES[PurePosixPath(path).name]
    return before is not None and all(_table(before, keys) == _table(current, keys) for keys in tables)


def _earliest_parent(repo: Repo, context: Repair, path: str) -> dict[str, object] | None:
    """The table of the first parent of the breaking commit, when the fork lies on the main line, the default branch
    is unreadable too, and the searches from the fork, the base and the tip find the same breaking commit."""
    if context.main is None or context.commits[0] not in context.main[1]:
        return None
    tip = context.main[0]
    if not _broken_toml(repo, tip, path):
        context.reason = f"{repo.main_ref} parses again: rebase onto it, there is nothing to repair"
        return None  # the default branch is readable (repaired already): an ordinary change, not a repair
    found = [_before_the_break(repo, commit, path) for commit in (*context.commits, tip)]
    if any(item is None for item in found):
        return None
    if len({item[0] for item in found if item}) != 1:
        context.reason = "the fork point, the base and the tip of the default branch were broken by different commits"
        return None
    return found[0][1] if found[0] else None


def _only_repairs(repo: Repo, changed: Iterable[str], rules: Globs, context: Repair) -> list[str]:
    """The changed paths, when every one of them is a repaired manifest and nothing else changed; else empty."""
    paths = sorted(changed)
    if not paths or any(PurePosixPath(path).name not in LINT_TABLES or rules.gate(path) for path in paths):
        return []
    return paths if all(_repair(repo, context, path) for path in paths) else []


def refusal(repo: Repo, context: Repair) -> str:
    """The part of the message that explains why a manifest that does not parse was not accepted as a repair."""
    if not context.refused:
        return ""
    main = repo.main_ref
    text = f"; {context.reason}" if context.reason else ""
    return text + (
        "; a manifest that does not parse can be repaired only alone in the PR and only with the lint tables of "
        f"the commit before it broke ({', '.join(context.refused[:_SHOWN])}), from a fork point on the "
        f"first-parent line of {main} (a missing {main} refuses it too): take them from there, change lints in "
        "a PR of their own"
    )
