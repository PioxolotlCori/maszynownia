"""U9 (N8, ADR 0002 and 0014): gate files and code do not change in the same diff.

A gate is a rule that checks the agent (CI pipeline, lint and dependency policy, `.masz/config.toml`, hooks; not debt
files or retrospectives). Loosening a gate is class Z3, so a gate change must be reviewable on its own: mixed with
code, a loosened lint can hide the code it lets through. Cargo.toml and pyproject.toml hold dependencies and lint
settings together; they count as gate files only when their lint tables change, and as code only when the rest
changes. The code and gate globs are those of the current config and of the config where the branch forked, so a PR
cannot narrow them for itself. Test files (`[trace] tests` of both configs) are not code, as in U8.

Symlinks are not analysed (owner decision 19.12.2026): every changed symlink and every path a symlink points to or
into counts as a gate, so a symlink changes with code only in a PR of its own. The first PR that adds
`.masz/config.toml` (none at the fork) is exempt: entering the rules moves gates and code together."""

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
_MASZ = CONFIG_PATH.split("/", 1)[0]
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


@dataclass(frozen=True)
class Globs:
    """What counts as code, test and gate: globs of both configs, and the symlinks of the index and the fork."""

    code: tuple[str, ...]
    gates: tuple[str, ...]
    tests: tuple[tuple[str, ...], ...] = ()  # `[trace] tests` of each config: a test only when all of them agree
    links: frozenset[str] = frozenset()  # symlink paths
    targets: frozenset[str] = frozenset()  # what they point to, inside the repo

    def gate(self, path: str) -> bool:
        if matches(path, self.gates) or path in self.links:
            return True
        return any(path == target or path.startswith(target + "/") for target in self.targets)

    def test(self, path: str) -> bool:
        return bool(self.tests) and all(matches(path, globs) for globs in self.tests)


@dataclass(frozen=True)
class Tree:
    """Symlinks of the index (with the working tree) and of the fork commit."""

    links: frozenset[str]
    targets: frozenset[str]
    fork_links: frozenset[str]


def _inside(target: str) -> bool:
    return target not in ("", ".", "..") and not target.startswith(("../", "/"))


def _tree(repo: Repo, fork: str, changed: Iterable[str]) -> Tree:
    links: set[str] = set()
    targets: set[str] = set()
    fork_links: set[str] = set()
    index = [(e, 1, False) for e in git(repo.root, "ls-files", "-s", "-z").split("\0") if e]  # mode sha stage\tpath
    tree = [(e, 2, True) for e in git(repo.root, "ls-tree", "-r", "-z", fork).split("\0") if e]  # mode type sha\tpath
    for entry, sha_column, at_fork in index + tree:
        meta, _, path = entry.partition("\t")
        fields = meta.split()
        if not fields or fields[0] != _SYMLINK:
            continue
        links.add(path)
        if at_fork:
            fork_links.add(path)
        target = git(repo.root, "cat-file", "-p", fields[sha_column]).strip()
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        if not target.startswith("/") and _inside(resolved):
            targets.add(resolved)
    links.update(path for path in changed if (repo.root / path).is_symlink())  # not staged yet
    return Tree(frozenset(links), frozenset(targets), frozenset(fork_links))


Globbed = tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]  # code, gates, tests


def _lenient(text: str) -> Globbed | None:
    """`[trace] code`, `[gates] paths`, `[trace] tests` of a config that is valid TOML but fails strict validation."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    found: list[tuple[str, ...]] = []
    default = Config().trace
    for table, key, fallback in (
        ("trace", "code", default.code),
        ("gates", "paths", ()),
        ("trace", "tests", default.tests),
    ):
        section = raw.get(table)
        value = section.get(key) if isinstance(section, dict) else None
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            found.append(tuple(str(item) for item in value))
        else:
            found.append(fallback)
    return found[0], found[1], found[2]


_ADOPTION = object()


def _fork_config(repo: Repo, fork: str, tree: Tree) -> Globbed | object | None:
    """Globs of the config where the branch forked; `_ADOPTION` without one; None if unreadable or behind a symlink."""
    if tree.fork_links & {_MASZ, CONFIG_PATH}:
        return None
    text = repo.read_at(fork, CONFIG_PATH)
    if text is None:
        return _ADOPTION
    try:
        config = parse_config(text)
    except ConfigError:
        return _lenient(text)
    return config.trace.code, config.gates.paths, config.trace.tests


def _strict(text: str | None) -> str | None:
    """None stays None; text with bytes that were not UTF-8 (decoded as surrogates) is unreadable."""
    if text is not None:
        text.encode("utf-8")  # raises UnicodeEncodeError on surrogates
    return text


def _manifest_change(repo: Repo, fork: str, path: str, tables: tuple[tuple[str, ...], ...]) -> tuple[bool, bool]:
    full = repo.root / path
    try:
        current = full.read_text(encoding="utf-8") if full.is_file() else None
        return _split_change(_strict(repo.read_at(fork, path, raw=True)), current, tables)
    except UnicodeError:
        return True, True


def classify(repo: Repo, changed: Iterable[str], fork: str, rules: Globs) -> tuple[list[str], list[str]]:
    """(gate files, code files) among the changed paths; a manifest can be both (lint tables and dependencies)."""
    gate, code = [], []
    for path in sorted(changed):
        if rules.gate(path):
            gate.append(path)
            continue
        tables = LINT_TABLES.get(PurePosixPath(path).name)
        lints, rest = (False, True) if tables is None else _manifest_change(repo, fork, path, tables)
        if lints:
            gate.append(path)
        if rest and matches(path, rules.code) and not rules.test(path):
            code.append(path)
    return gate, code


def check_separation(repo: Repo, trace: TraceConfig, gates: GatesConfig, base: str | None) -> RuleResult:
    """U9: a diff touches gate files or code, not both. Without --base the uncommitted changes against HEAD count."""
    revision = base or "HEAD"
    try:
        changed = repo.changed_since(revision)
        fork = git(repo.root, "merge-base", revision, "HEAD").strip()  # manifests compared where the branch forked
        tree = _tree(repo, fork, changed)
        forked = _fork_config(repo, fork, tree)
        if forked is _ADOPTION:  # the PR that enters the rules
            return RuleResult("U9", TITLE, [])
        default = Config().trace
        code_globs, gate_globs, test_globs = forked if isinstance(forked, tuple) else (default.code, (), default.tests)
        rules = Globs(
            trace.code + code_globs, gates.paths + gate_globs, (trace.tests, test_globs), tree.links, tree.targets
        )
        gate, code = classify(repo, changed, fork, rules)
    except GitError as exc:
        message = f"cannot read base {revision!r}: {exc}"
        return RuleResult("U9", TITLE, [Finding("U9", ".", message, Status.UNMEASURED)])
    findings = []
    if forked is None:
        message = (
            f"{CONFIG_PATH} at the fork point is not valid TOML or is a symlink: its globs are not known "
            "(defaults used)"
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
