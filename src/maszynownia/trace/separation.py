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

A repair of a manifest that does not parse is the one case where a manifest passes alone although its lint tables
cannot be compared with the fork: the PR changes nothing but such manifests (no other file, not even a README), each
is invalid TOML at the fork and at `--base` (it exists in both, valid UTF-8), and valid now (a regular UTF-8 file, no
symlink on the way). The commit that broke it is searched on the first-parent line (`git log --first-parent
--topo-order`, at most 50 commits touching the file) from the fork and from `--base`: the first commit where it
does not parse and its first parent has a readable version (a file created broken, moved or without a readable
ancestor has none). The fork must lie on the first-parent line of the default branch, and the manifest must not parse
at the tip of the default branch either (when main is readable again, the PR is no repair). The searches from the
fork, from `--base` and from the tip must find the same breaking commit, and the new manifest must have exactly the
lint tables of its first parent (all tables of one commit, never mixed). That PR is a gate PR of its own (class Z3:
reviewed alone) and passes with a note; anything else stays as it was. The guarantee assumes a default branch made
of merged PRs (a merge commit whose first parent is the previous tip, or a squash); direct pushes, fast-forwards and
rebases put the commits of a PR on the line and are
outside the trust boundary (they bypass every gate anyway, ADR 0002).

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
_HISTORY = 50  # commits of the main line touching a broken manifest that are searched for the one that broke it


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
    repo: Repo, commits: tuple[str, ...], path: str, tables: tuple[tuple[str, ...], ...], *, moved: bool
) -> tuple[bool, bool]:
    """(lint tables changed, anything else changed) since the fork (`commits[0]`).

    A new member manifest (absent in every compared commit, nothing moved in the diff) that only inherits the root
    workspace's lint policy changes no gate. A symlink, or a file that is not UTF-8 in any version, is both."""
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
    return lints, rest


def _state(repo: Repo, commit: str, path: str) -> object:
    """The manifest in `commit`: None when absent, its table, `_UNREADABLE` when not valid TOML or not UTF-8."""
    raw = repo.read_at(commit, path, raw=True)
    if raw is None:
        return None
    try:
        return _parse(_strict(raw))
    except UnicodeError:
        return _UNREADABLE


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


def _gone(full: Path) -> bool:
    """A changed manifest that is no longer a regular file: deleted, or replaced by a directory or a symlink."""
    return full.is_symlink() or not full.is_file()


def classify(
    repo: Repo, changed: Iterable[str], commits: tuple[str, ...], rules: Globs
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
            lints, rest = _manifest_change(repo, commits, path, tables, moved=moved)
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
        rules = _rules(trace, gates, configs, tree)
        gate, code, whole = classify(repo, changed, tuple(commits), rules)
        context = Repair(
            tuple(commits), _main_line(repo, repo.main_ref, tuple(commits), changed) if gate and code else None
        )
        repaired = _only_repairs(repo, changed, rules, context) if gate and code else []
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
    if repaired:
        notes = [
            f"U9 {path}: repair of a manifest that did not parse at the fork and at the base; its lint tables are "
            "those of the commit before the break (a gate PR of its own, class Z3: review it alone, ADR 0002)"
            for path in repaired
        ]
        return RuleResult("U9", TITLE, findings, notes)
    if not gate or not code or _indivisible({*gate, *code}, whole):
        return RuleResult("U9", TITLE, findings)
    shown = ", ".join(code[:_SHOWN]) + (", ..." if len(code) > _SHOWN else "")
    message = (
        f"gate file changed together with code ({shown}): split the gate change into its own PR "
        "(ADR 0014: loosening a gate is Z3 and is reviewed on its own)"
    )
    if context.refused:
        main = repo.main_ref
        if context.reason:
            message += f"; {context.reason}"
        message += (
            "; a manifest that does not parse can be repaired only alone in the PR and only with the lint tables of "
            f"the commit before it broke ({', '.join(context.refused[:_SHOWN])}), from a fork point on the "
            f"first-parent line of {main} (a missing {main} refuses it too): take them from there, change lints in "
            "a PR of their own"
        )
    return RuleResult("U9", TITLE, [*findings, *(Finding("U9", path, message) for path in gate)])
