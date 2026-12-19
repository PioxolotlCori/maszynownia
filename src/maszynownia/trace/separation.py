"""U9 (N8, ADR 0002 and 0014): gate files and code do not change in the same diff.

A gate is a rule that checks the agent (CI pipeline, lint and dependency policy, `.masz/`, hooks, debt files).
Loosening a gate is class Z3, so a gate change must be reviewable on its own: mixed with code, a loosened lint can
hide the code it lets through. Cargo.toml and pyproject.toml hold dependencies and lint settings together; they count
as gate files only when their lint tables change, and as code only when the rest changes. The code and gate globs are
those of the current config and of the config where the branch forked, so a PR cannot narrow them for itself; the
target of a symlinked gate file is a gate too.
"""

from __future__ import annotations

import posixpath
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath

from maszynownia.common import (
    CONFIG_PATH,
    Config,
    ConfigError,
    Finding,
    GatesConfig,
    GitError,
    Repo,
    RuleResult,
    Status,
    TraceConfig,
    git,
    matches,
    parse_config,
)

TITLE = "gate files and code change in separate PRs"
LINT_TABLES: dict[str, tuple[tuple[str, ...], ...]] = {
    "Cargo.toml": (("lints",), ("workspace", "lints")),
    "pyproject.toml": (("tool", "ruff"), ("tool", "mypy")),
}
_UNREADABLE = object()
_SYMLINK = "120000"
_SHOWN = 3  # code paths named in the message


def _table(doc: object, keys: tuple[str, ...]) -> object:
    for key in keys:
        if not isinstance(doc, dict):
            return None
        doc = doc.get(key)
    return doc


def _drop(doc: dict[str, object], keys: tuple[str, ...]) -> dict[str, object]:
    """A copy of `doc` without the nested table `keys`; parent tables left empty by that are dropped too."""
    copy = dict(doc)
    child = copy.get(keys[0])
    if len(keys) == 1:
        copy.pop(keys[0], None)
    elif isinstance(child, dict):
        rest = _drop(child, keys[1:])
        if rest:
            copy[keys[0]] = rest
        else:
            copy.pop(keys[0])
    return copy


def _without(doc: dict[str, object], tables: Iterable[tuple[str, ...]]) -> dict[str, object]:
    """A copy of the parsed TOML without the given (nested) tables."""
    for keys in tables:
        doc = _drop(doc, keys)
    return doc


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


_HOPS = 8  # symlink hops followed (a chain longer than this, or a loop, stops there)


@dataclass(frozen=True)
class Globs:
    """What counts as code and as a gate: both configs' globs and the symlinks that can make a path a gate."""

    code: tuple[str, ...]
    gates: tuple[str, ...]
    links: frozenset[tuple[str, str]] = frozenset()  # (link, target) pairs, targets inside the repo

    def aliases(self, path: str) -> set[str]:
        """`path` and every path that reaches it through symlinks (directory links and chains included)."""
        found, frontier = {path}, {path}
        for _ in range(_HOPS):
            step = {
                link + seen[len(target) :]
                for seen in frontier
                for link, target in self.links
                if seen == target or seen.startswith(target + "/")
            }
            frontier = step - found
            if not frontier:
                break
            found |= frontier
        return found

    def gate(self, path: str) -> bool:
        return any(matches(alias, self.gates) for alias in self.aliases(path))


def _inside(target: str) -> bool:
    return target not in ("", ".", "..") and not target.startswith(("../", "/"))


def _symlinks(repo: Repo, fork: str) -> frozenset[tuple[str, str]]:
    """Symlinks in the index and in the fork commit as (link, target relative to the repo root) pairs."""
    links = set()
    index = [(e, 1) for e in git(repo.root, "ls-files", "-s", "-z").split("\0") if e]  # mode sha stage\tpath
    tree = [(e, 2) for e in git(repo.root, "ls-tree", "-r", "-z", fork).split("\0") if e]  # mode type sha\tpath
    for entry, sha_column in index + tree:
        meta, _, path = entry.partition("\t")
        fields = meta.split()
        if fields and fields[0] == _SYMLINK:
            target = git(repo.root, "cat-file", "-p", fields[sha_column]).strip()
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
            if not target.startswith("/") and _inside(resolved):
                links.add((path, resolved))
    return frozenset(links)


def _lenient(text: str) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
    """`[trace] code` and `[gates] paths` of a config that is valid TOML but fails strict validation (an older one)."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    found: list[tuple[str, ...]] = []
    for table, key, default in (("trace", "code", Config().trace.code), ("gates", "paths", ())):
        section = raw.get(table)
        value = section.get(key) if isinstance(section, dict) else None
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            found.append(tuple(str(item) for item in value))
        else:
            found.append(default)
    return found[0], found[1]


def _fork_config(repo: Repo, fork: str) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
    """(code globs, gate globs) of the config where the branch forked: the defaults without one; None if unreadable."""
    text = repo.read_at(fork, CONFIG_PATH)
    if text is None:
        return Config().trace.code, ()
    try:
        config = parse_config(text)
    except ConfigError:
        return _lenient(text)
    return config.trace.code, config.gates.paths


def _strict(text: str | None) -> str | None:
    """None stays None; text with bytes that were not UTF-8 (decoded as surrogates) is unreadable."""
    if text is not None:
        text.encode("utf-8")  # raises UnicodeEncodeError on surrogates
    return text


def _manifest_change(repo: Repo, fork: str, path: str, tables: tuple[tuple[str, ...], ...]) -> tuple[bool, bool]:
    full = repo.root / path
    if full.is_symlink():  # a linked manifest is not parsed through the link: count it as both
        return True, True
    try:
        current = full.read_text(encoding="utf-8") if full.is_file() else None
        return _split_change(_strict(repo.read_at(fork, path, raw=True)), current, tables)
    except UnicodeError:
        return True, True


def classify(repo: Repo, changed: Iterable[str], fork: str, rules: Globs) -> tuple[list[str], list[str]]:
    """(gate files, code files) among the changed paths; a manifest can be both (lint tables and dependencies)."""
    gate, code = [], []
    for path in sorted(changed):
        tables = LINT_TABLES.get(PurePosixPath(path).name)
        if rules.gate(path):
            gate.append(path)
            continue
        lints, rest = (False, True) if tables is None else _manifest_change(repo, fork, path, tables)
        if lints:
            gate.append(path)
        if rest and matches(path, rules.code):
            code.append(path)
    return gate, code


def check_separation(repo: Repo, trace: TraceConfig, gates: GatesConfig, base: str | None) -> RuleResult:
    """U9: a diff touches gate files or code, not both. Without --base the uncommitted changes against HEAD count."""
    revision = base or "HEAD"
    try:
        changed = repo.changed_since(revision)
        fork = git(repo.root, "merge-base", revision, "HEAD").strip()  # manifests compared where the branch forked
        forked = _fork_config(repo, fork)
        code_globs, gate_globs = forked or (Config().trace.code, ())
        rules = Globs(trace.code + code_globs, gates.paths + gate_globs, _symlinks(repo, fork))
        gate, code = classify(repo, changed, fork, rules)
    except GitError as exc:
        message = f"cannot read base {revision!r}: {exc}"
        return RuleResult("U9", TITLE, [Finding("U9", ".", message, Status.UNMEASURED)])
    findings = []
    if forked is None:
        message = (
            f"{CONFIG_PATH} at the fork point is not valid TOML: its code and gate globs are not known (defaults used)"
        )
        findings.append(Finding("U9", CONFIG_PATH, message, Status.UNMEASURED))
    if not gate or not code:
        return RuleResult("U9", TITLE, findings)
    shown = ", ".join(code[:_SHOWN]) + (", ..." if len(code) > _SHOWN else "")
    message = (
        f"gate file changed together with code ({shown}): split the gate change into its own PR "
        "(ADR 0014: loosening a gate is Z3 and is reviewed on its own)"
    )
    return RuleResult("U9", TITLE, [*findings, *(Finding("U9", path, message) for path in gate)])
