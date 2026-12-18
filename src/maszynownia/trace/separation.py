"""U9 (N8, ADR 0002 and 0014): gate files and code do not change in the same diff.

A gate is a rule that checks the agent (CI pipeline, lint and dependency policy, `.masz/`, hooks, debt files).
Loosening a gate is class Z3, so a gate change must be reviewable on its own: mixed with code, a loosened lint can
hide the code it lets through. Cargo.toml and pyproject.toml hold dependencies and lint settings together; they count
as gate files only when their lint tables change, and as code only when the rest changes.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from pathlib import PurePosixPath

from maszynownia.common import Finding, GatesConfig, GitError, Repo, RuleResult, Status, TraceConfig, git, matches

TITLE = "gate files and code change in separate PRs"
LINT_TABLES: dict[str, tuple[tuple[str, ...], ...]] = {
    "Cargo.toml": (("lints",), ("workspace", "lints")),
    "pyproject.toml": (("tool", "ruff"), ("tool", "mypy")),
}
_UNREADABLE = object()
_SHOWN = 3  # code paths named in the message


def _table(doc: object, keys: tuple[str, ...]) -> object:
    for key in keys:
        if not isinstance(doc, dict):
            return None
        doc = doc.get(key)
    return doc


def _without(doc: dict[str, object], tables: Iterable[tuple[str, ...]]) -> dict[str, object]:
    """A copy of the parsed TOML without the given (nested) tables."""
    copy: dict[str, object] = dict(doc)
    for keys in tables:
        parent: dict[str, object] = copy
        for key in keys[:-1]:
            child = parent.get(key)
            if not isinstance(child, dict):
                break
            parent[key] = child = dict(child)
            parent = child
        else:
            parent.pop(keys[-1], None)
    return copy


def _parse(text: str | None) -> object:
    if text is None:
        return {}
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return _UNREADABLE


def _split_change(old: str | None, new: str | None, tables: tuple[tuple[str, ...], ...]) -> tuple[bool, bool]:
    """(lint tables changed, anything else changed) between two versions of a manifest; unreadable = both."""
    before, after = _parse(old), _parse(new)
    if not isinstance(before, dict) or not isinstance(after, dict):
        return True, True
    lints = any(_table(before, keys) != _table(after, keys) for keys in tables)
    return lints, _without(before, tables) != _without(after, tables)


def _current(repo: Repo, path: str) -> str | None:
    return repo.read(path) if (repo.root / path).is_file() else None


def classify(
    repo: Repo, changed: Iterable[str], base: str, trace: TraceConfig, gates: GatesConfig
) -> tuple[list[str], list[str]]:
    """(gate files, code files) among the changed paths; a manifest can be both (lint tables and dependencies)."""
    gate, code = [], []
    for path in sorted(changed):
        tables = LINT_TABLES.get(PurePosixPath(path).name)
        if matches(path, gates.paths):
            gate.append(path)
            continue
        lints, rest = (
            (False, True) if tables is None else _split_change(repo.read_at(base, path), _current(repo, path), tables)
        )
        if lints:
            gate.append(path)
        if rest and matches(path, trace.code):
            code.append(path)
    return gate, code


def check_separation(repo: Repo, trace: TraceConfig, gates: GatesConfig, base: str | None) -> RuleResult:
    """U9: a diff touches gate files or code, not both. Without --base the uncommitted changes against HEAD count."""
    revision = base or "HEAD"
    try:
        changed = repo.changed_since(revision)
        fork = git(repo.root, "merge-base", revision, "HEAD").strip()  # manifests compared where the branch forked
        gate, code = classify(repo, changed, fork, trace, gates)
    except GitError as exc:
        message = f"cannot read base {revision!r}: {exc}"
        return RuleResult("U9", TITLE, [Finding("U9", ".", message, Status.UNMEASURED)])
    if not gate or not code:
        return RuleResult("U9", TITLE, [])
    shown = ", ".join(code[:_SHOWN]) + (", ..." if len(code) > _SHOWN else "")
    message = (
        f"gate file changed together with code ({shown}): split the gate change into its own PR "
        "(ADR 0014: loosening a gate is Z3 and is reviewed on its own)"
    )
    return RuleResult("U9", TITLE, [Finding("U9", path, message) for path in gate])
