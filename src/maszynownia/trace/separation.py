"""U9 (N8, ADR 0002 and 0014): gate files and code do not change in the same diff.

A gate is a rule that checks the agent (CI pipeline, lint and dependency policy, `.masz/config.toml`, hooks; not debt
files or retrospectives). Loosening a gate is class Z3, so a gate change must be reviewable on its own: mixed with
code, a loosened lint can hide the code it lets through. Cargo.toml and pyproject.toml hold dependencies and lint
settings together; they count as gate files only when their lint tables change, and as code only when the rest
changes. The code and gate globs are those of the current config and of the config where the branch forked, so a PR
cannot narrow them for itself. Test files (`[trace] tests` of both configs) are not code, as in U8.

A new member Cargo manifest (absent at the fork and at `--base`, no other manifest deleted in the diff, not the root
one, no `workspace` key of its own or in `[package]`, no nested workspace above it, the root manifest has
`[workspace.lints]`) whose only lint table is `[lints]` with the single key `workspace = true` is not a gate change:
it inherits the approved policy of the root workspace, so a new crate can come with its code. Any other lints, every
change of `[workspace.lints]` (an added `allow` too), an existing manifest and a symlink stay gates.

A manifest that is invalid TOML at the fork and at `--base` (both versions exist and neither parses) and valid now has
nothing at the fork to compare its lint tables with, so it would count as a lint change and a code change at once and
no PR could repair it (a key repeated by merging two PRs broke the `Cargo.toml` of the kernel). Its history is read
back from the fork to the commit that broke it (at most 50 commits touching the file): when every lint table of the
repaired manifest equals that table in a parent of the breaking commit, the lints did not change, the rest of the
manifest is an ordinary change (code) and the PR passes, with a note that it is a repair (class Z3 to review). Lints
that differ, no readable ancestor in reach, a file missing at the fork or at `--base`, a symlink, bytes that are not
UTF-8: as before, a gate together with code.

Symlinks are not analysed (owner decision 19.12.2026): every changed symlink and every path a symlink points to or
into counts as a gate, so a symlink changes with code only in a PR of its own. The first PR that adds
`.masz/config.toml` (none at the fork) is exempt: entering the rules moves gates and code together."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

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
_HISTORY = 50  # commits touching a broken manifest that are searched for the one that broke it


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
        if matches(path, self.gates) or path in self.links or "." in self.targets:
            return True
        return any(path == target or path.startswith(target + "/") for target in self.targets)

    def test(self, path: str) -> bool:
        return bool(self.tests) and all(matches(path, globs) for globs in self.tests)


@dataclass(frozen=True)
class Tree:
    """Symlinks of the index (with the working tree) and of the commits compared (the fork and `--base`)."""

    links: frozenset[str]
    targets: frozenset[str]
    committed: dict[str, frozenset[str]]  # commit -> its symlink paths


_HOPS = 8  # symlinked directories followed while resolving one target; more (or a loop) = the whole repo


def _resolve(link: str, raw: str, raws: dict[str, str]) -> str | None:
    """Repo-relative path the symlink `link` -> `raw` points to, through symlinked directories on the way.

    `..` after a symlinked directory goes up from that directory's target, as the file system does, not
    lexically. "." = the repo root; None = outside the repo; too many hops = the root (everything is a gate).
    """
    if raw.startswith("/"):
        return None
    parts = link.split("/")[:-1] + raw.split("/")
    out: list[str] = []
    hops = 0
    while parts:
        part = parts.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if not out:
                return None
            out.pop()
            continue
        out.append(part)
        prefix = "/".join(out)
        if parts and prefix in raws:  # a symlinked directory on the way: continue from where it points
            hops += 1
            if hops > _HOPS or raws[prefix].startswith("/"):
                return "." if hops > _HOPS else None
            out.pop()
            parts = raws[prefix].split("/") + parts
    return "/".join(out) or "."


def _symlinks(repo: Repo, entries: str, sha_column: int) -> dict[str, str]:
    """Symlink path -> raw target from `git ls-files -s -z` (sha in column 1) or `git ls-tree -r -z` (column 2)."""
    raws: dict[str, str] = {}
    for entry in entries.split("\0"):
        meta, _, path = entry.partition("\t")
        fields = meta.split()
        if fields and fields[0] == _SYMLINK:
            raws[path] = git(repo.root, "cat-file", "-p", fields[sha_column])  # exact bytes: no strip
    return raws


def _tree(repo: Repo, commits: Iterable[str], changed: Iterable[str]) -> Tree:
    index = _symlinks(repo, git(repo.root, "ls-files", "-s", "-z"), 1)
    for path in changed:  # symlinks not staged yet
        full = repo.root / path
        if full.is_symlink():
            index[path] = os.readlink(full).replace("\\", "/")
    trees = {commit: _symlinks(repo, git(repo.root, "ls-tree", "-r", "-z", commit), 2) for commit in commits}
    targets = {_resolve(link, raw, raws) for raws in (index, *trees.values()) for link, raw in raws.items()}
    links = frozenset(index).union(*trees.values())
    committed = {commit: frozenset(raws) for commit, raws in trees.items()}
    return Tree(links, frozenset(t for t in targets if t), committed)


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


_ABSENT = object()


def _config_at(repo: Repo, commit: str, links: frozenset[str]) -> Globbed | object | None:
    """Globs of the config in `commit`; `_ABSENT` without one; None if unreadable or behind a symlink."""
    if links & {_MASZ, CONFIG_PATH}:
        return None
    text = repo.read_at(commit, CONFIG_PATH)
    if text is None:
        return _ABSENT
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


_INHERITED = {"workspace": True}  # `[lints] workspace = true`: the member takes the workspace lints as they are
_CARGO = "Cargo.toml"


def _inherits_only(path: str, doc: object) -> bool:
    """A member manifest (not the root one) whose only lint table is exactly `[lints] workspace = true`, with no
    `workspace` key of its own (no `[workspace]`, no `package.workspace` pointing at another workspace)."""
    if PurePosixPath(path).name != _CARGO or path == _CARGO or not isinstance(doc, dict) or "workspace" in doc:
        return False
    package = doc.get("package")
    if isinstance(package, dict) and "workspace" in package:
        return False
    lints = doc.get("lints")
    return isinstance(lints, dict) and lints.keys() == _INHERITED.keys() and lints["workspace"] is True


def _toml_file(repo: Repo, path: str) -> object:
    """None when nothing is at `path`; the parsed table of a regular UTF-8 TOML file; `_UNREADABLE` for anything
    else (a symlink, a directory, bytes that are not UTF-8, broken TOML), so callers fail closed."""
    full = repo.root / path
    if full.is_symlink():
        return _UNREADABLE
    if not full.exists():
        return None
    if not full.is_file():
        return _UNREADABLE
    try:
        return _parse(full.read_text(encoding="utf-8"))
    except UnicodeError:
        return _UNREADABLE


def _inherits_root_policy(repo: Repo, path: str) -> bool:
    """The root manifest is readable and has a `[workspace.lints]` table, and every manifest between it and `path`
    is absent or readable without a `workspace` key (no nested workspace, nothing unreadable or linked)."""
    root = _toml_file(repo, _CARGO)
    if not isinstance(root, dict) or not isinstance(_table(root, ("workspace", "lints")), dict):
        return False
    for parent in PurePosixPath(path).parent.parents:  # directories strictly above the crate, up to the root
        if str(parent) == ".":
            continue
        doc = _toml_file(repo, f"{parent}/{_CARGO}")
        if doc is not None and (not isinstance(doc, dict) or "workspace" in doc):
            return False
    return True


def _linked(repo: Repo, path: str) -> bool:
    """The path or a directory on the way to it is a symlink on disk (tracked or not)."""
    full = repo.root / path
    return full.is_symlink() or any(parent.is_symlink() for parent in full.parents if repo.root in parent.parents)


def _manifest_change(
    repo: Repo,
    commits: tuple[str, ...],
    path: str,
    *,
    moved: bool,
    repairs: Repairs | None = None,
) -> tuple[bool, bool]:
    """(lint tables changed, anything else changed) since the fork (`commits[0]`).

    A new member manifest (absent in every compared commit, nothing moved in the diff) that only inherits the root
    workspace's lint policy changes no gate. A symlink, or a file that is not UTF-8 in any version, is both."""
    tables = LINT_TABLES[PurePosixPath(path).name]
    full = repo.root / path
    if _linked(repo, path):
        return True, True
    try:
        current = full.read_text(encoding="utf-8", newline="") if full.is_file() else None
        versions = [_strict(repo.read_at(commit, path, raw=True)) for commit in commits]
    except UnicodeError:
        return True, True
    lints, rest = _split_change(versions[0], current, tables)
    new = not moved and all(version is None for version in versions)
    if new and current is not None and _inherits_only(path, _parse(current)) and _inherits_root_policy(repo, path):
        return False, rest
    if lints and rest and not moved and _is_repair(repo, commits, path, versions, current):
        if repairs is not None:
            repairs.done.append(path)
        return False, True
    if lints and rest and repairs is not None and all(v is not None and _parse(v) is _UNREADABLE for v in versions):
        repairs.refused.append(path)
    return lints, rest


@dataclass
class Repairs:
    """Manifests that were repaired (lint tables as before the break) and ones whose repair was refused."""

    done: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)


def _lints_before_the_break(repo: Repo, fork: str, path: str, current: object) -> bool:
    """Walks back from the fork to the commit that broke `path`; true when every lint table of `current` equals that
    table in a readable parent of that commit."""
    tables = LINT_TABLES[PurePosixPath(path).name]
    log = git(repo.root, "log", "--full-history", f"-n{_HISTORY}", "--format=%H %P", fork, "--", path)
    for line in log.splitlines():
        commit, *parents = line.split()
        if _parse(_strict(repo.read_at(commit, path, raw=True))) is not _UNREADABLE:
            return False  # a readable version before the break was found: the history is not what a repair expects
        before = [_parse(_strict(repo.read_at(parent, path, raw=True))) for parent in parents]
        readable = [doc for doc in before if isinstance(doc, dict) and doc]
        if readable:
            return all(any(_table(current, keys) == _table(doc, keys) for doc in readable) for keys in tables)
    return False


def _is_repair(
    repo: Repo, commits: tuple[str, ...], path: str, versions: list[str | None], current: str | None
) -> bool:
    """The manifest exists and is invalid TOML in every compared commit, is valid TOML now, and has the lint tables it
    had before the break."""
    if current is None or any(version is None for version in versions):
        return False
    if any(_parse(version) is not _UNREADABLE for version in versions):
        return False
    doc = _parse(current)
    return isinstance(doc, dict) and _lints_before_the_break(repo, commits[0], path, doc)


def _gone(full: Path) -> bool:
    """A changed manifest that is no longer a regular file: deleted, or replaced by a directory or a symlink."""
    return full.is_symlink() or not full.is_file()


def classify(
    repo: Repo, changed: Iterable[str], commits: tuple[str, ...], rules: Globs, repairs: Repairs | None = None
) -> tuple[list[str], list[str], set[str]]:
    """(gate files, code files, whole gates) among the changed paths. One path can be both: a manifest whose lint
    tables and the rest changed (divisible), or a whole gate (glob, symlink) that is also code (indivisible)."""
    gate, code, whole = [], [], set()
    changed = sorted(changed)
    # a manifest deleted in the same diff: the new one may be a moved crate whose lints changed on the way
    moved = any(PurePosixPath(path).name == _CARGO and _gone(repo.root / path) for path in changed)
    for path in changed:
        tables = LINT_TABLES.get(PurePosixPath(path).name)
        if rules.gate(path):
            lints, rest = True, True
            whole.add(path)
        elif tables is None:
            lints, rest = False, True
        else:
            lints, rest = _manifest_change(repo, commits, path, moved=moved, repairs=repairs)
        if lints:
            gate.append(path)
        if rest and matches(path, rules.code) and not rules.test(path):
            code.append(path)
    return gate, code, whole


def _indivisible(paths: set[str], whole: set[str]) -> bool:
    """One file that is both gate and code and cannot be split (a manifest can, unless it is a gate as a whole:
    lint tables in one PR, the rest in another): changing it alone is a gate PR of its own."""
    if len(paths) != 1:
        return False
    path = next(iter(paths))
    return path in whole or PurePosixPath(path).name not in LINT_TABLES


def _rules(trace: TraceConfig, gates: GatesConfig, configs: list[Globbed | object | None], tree: Tree) -> Globs:
    """Current globs plus those of every compared commit (defaults where its config is unreadable; a commit without
    a config adds nothing, at least one has one)."""
    default = Config().trace
    found = [c if isinstance(c, tuple) else (default.code, (), default.tests) for c in configs if c is not _ABSENT]
    code = trace.code + tuple(g for c in found for g in c[0])
    gate = gates.paths + tuple(g for c in found for g in c[1])
    return Globs(code, gate, (trace.tests, *(c[2] for c in found)), tree.links, tree.targets)


def check_separation(repo: Repo, trace: TraceConfig, gates: GatesConfig, base: str | None) -> RuleResult:
    """U9: a diff touches gate files or code, not both. Without --base the uncommitted changes against HEAD count.

    Globs and symlinks come from the fork and from `--base` (they differ when the branch forked earlier)."""
    revision = base or "HEAD"
    try:
        changed = repo.changed_since(revision)
        fork = git(repo.root, "merge-base", revision, "HEAD").strip()  # manifests compared where the branch forked
        commits = dict.fromkeys((fork, git(repo.root, "rev-parse", f"{revision}^{{commit}}").strip()))
        tree = _tree(repo, commits, changed)
        configs = [_config_at(repo, commit, tree.committed[commit]) for commit in commits]
        if all(config is _ABSENT for config in configs):  # the PR that enters the rules
            return RuleResult("U9", TITLE, [])
        repairs = Repairs()
        gate, code, whole = classify(repo, changed, tuple(commits), _rules(trace, gates, configs, tree), repairs)
    except GitError as exc:
        message = f"cannot read base {revision!r}: {exc}"
        return RuleResult("U9", TITLE, [Finding("U9", ".", message, Status.UNMEASURED)])
    findings = []
    if any(config is None for config in configs):
        message = (
            f"{CONFIG_PATH} at the fork point or the base is not valid TOML or is a symlink: its globs are not known "
            "(defaults used)"
        )
        findings.append(Finding("U9", CONFIG_PATH, message, Status.UNMEASURED))
    notes = [
        f"U9 {path}: repair of a manifest that did not parse at the fork and at the base; its lint tables are those it "
        "had before the break, the rest is reviewed as code (a repair is a change of class Z3, ADR 0002)"
        for path in repairs.done
    ]
    if not gate or not code or _indivisible({*gate, *code}, whole):
        return RuleResult("U9", TITLE, findings, notes)
    shown = ", ".join(code[:_SHOWN]) + (", ..." if len(code) > _SHOWN else "")
    message = (
        f"gate file changed together with code ({shown}): split the gate change into its own PR "
        "(ADR 0014: loosening a gate is Z3 and is reviewed on its own)"
    )
    if repairs.refused:
        message += (
            "; a manifest that does not parse can be repaired together with code only with the lint tables of its "
            f"last readable version ({', '.join(repairs.refused[:_SHOWN])}): take them from there and change lints "
            "in a PR of their own"
        )
    return RuleResult("U9", TITLE, [*findings, *(Finding("U9", path, message) for path in gate)], notes)
