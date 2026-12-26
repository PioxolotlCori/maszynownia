"""U9 (ADR 0019): the files of the closed gate list and code do not change in the same diff.

The list is `DEFAULT_GATES` plus `[gates] paths`. Code is `[trace] code` without `[trace] tests`. The globs are those of
the current config, of the config where the branch forked and of the one in `--base`, so a PR cannot narrow them for
itself; a file is a test only when all of them say so. A PR with no `.masz/config.toml` at the fork and at `--base`
enters the rules and is exempt. One file that is both a gate and code cannot be split, so alone it passes. Symlinks are
not analysed. The other control files (`REVIEWED_GATES`) and the lint tables of the manifests only give a note: the
reviewer judges whether the change loosens a rule."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import PurePosixPath

from maszynownia.common import (
    CONFIG_PATH,
    REVIEWED_GATES,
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
_SHOWN = 3  # code paths named in the message
_ABSENT = object()
_UNREADABLE = object()


@dataclass(frozen=True)
class Globs:
    code: tuple[str, ...]
    gates: tuple[str, ...]
    tests: tuple[str, ...]


def _lenient(text: str) -> Globs | None:
    """Globs of a config that is valid TOML in another format (an unknown table or key); None when it is not TOML or
    a glob key is not a list of strings."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    default = Config().trace
    found: list[tuple[str, ...]] = []
    for table, key, fallback in (
        ("trace", "code", default.code),
        ("gates", "paths", ()),
        ("trace", "tests", default.tests),
    ):
        section = raw.get(table, {})
        value = section.get(key, list(fallback)) if isinstance(section, dict) else None
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            return None
        found.append(tuple(str(item) for item in value))
    return Globs(*found)


def _config_at(repo: Repo, commit: str) -> object:
    """Globs of the config in `commit`; `_ABSENT` without one; None if unreadable or behind a symlink (which would
    otherwise read as "no config" and exempt the diff)."""
    entries = git(repo.root, "ls-tree", "-z", commit, "--", CONFIG_PATH.split("/", 1)[0], CONFIG_PATH)
    if any(entry.startswith("120000 ") for entry in entries.split("\0")):
        return None
    text = repo.read_at(commit, CONFIG_PATH, raw=True)
    if text is None:
        return _ABSENT
    try:
        text.encode("utf-8")  # bytes that were not UTF-8 survive as surrogates
        config = parse_config(text)
    except UnicodeError:
        return None
    except ConfigError:
        return _lenient(text)
    return Globs(config.trace.code, config.gates.paths, config.trace.tests)


def _parse(text: str | None) -> object:
    """The table of a manifest, empty when it is absent, `_UNREADABLE` when it is not UTF-8 or not TOML."""
    if text is None:
        return {}
    try:
        text.encode("utf-8")
        return tomllib.loads(text)
    except (UnicodeError, tomllib.TOMLDecodeError):
        return _UNREADABLE


def _on_disk(repo: Repo, path: str) -> object:
    full = repo.root / path
    if not full.is_symlink() and not full.exists():
        return {}
    if full.is_symlink() or not full.is_file():
        return _UNREADABLE
    try:
        return _parse(full.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return _UNREADABLE


def _table(doc: object, keys: tuple[str, ...]) -> object:
    for key in keys:
        if not isinstance(doc, dict):
            return None
        doc = doc.get(key)
    return doc


def _lints_changed(repo: Repo, fork: str, path: str) -> bool:
    """A manifest whose lint tables differ from the fork, or cannot be read on either side."""
    tables = LINT_TABLES.get(PurePosixPath(path).name)
    if tables is None:
        return False
    before, after = _parse(repo.read_at(fork, path, raw=True)), _on_disk(repo, path)
    if not isinstance(before, dict) or not isinstance(after, dict):
        return True
    return any(_table(before, keys) != _table(after, keys) for keys in tables)


def _mixed(changed: list[str], current: Globs, configs: list[object]) -> list[Finding]:
    """A finding on every gate file when gate files and code changed, unless both are the same single file."""
    default = Config().trace
    unknown = Globs(default.code, (), default.tests)  # stands for an unreadable config
    every = [current, *(c if isinstance(c, Globs) else unknown for c in configs if c is not _ABSENT)]
    code_globs = [glob for c in every for glob in c.code]
    gate_globs = [glob for c in every for glob in c.gates]
    gate = [path for path in changed if matches(path, gate_globs)]
    code = [p for p in changed if matches(p, code_globs) and not all(matches(p, c.tests) for c in every)]
    if not gate or not code or len({*gate, *code}) == 1:
        return []
    shown = ", ".join(code[:_SHOWN]) + (", ..." if len(code) > _SHOWN else "")
    message = (
        f"gate file changed together with code ({shown}): split the gate change into its own PR "
        "(ADR 0014: loosening a gate is Z3 and is reviewed on its own)"
    )
    return [Finding("U9", path, message) for path in gate]


def check_separation(repo: Repo, trace: TraceConfig, gates: GatesConfig, base: str | None) -> RuleResult:
    """U9: a diff touches gate files or code, not both. Without --base the uncommitted changes against HEAD count."""
    revision = base or "HEAD"
    try:
        changed = sorted(repo.changed_since(revision))
        fork = git(repo.root, "merge-base", revision, "HEAD").strip()
        commits = dict.fromkeys((fork, git(repo.root, "rev-parse", f"{revision}^{{commit}}").strip()))
        configs = [_config_at(repo, commit) for commit in commits]
        notes = [
            f"U9 {path}: control file changed, the reviewer judges whether it loosens (then Z3)"
            for path in changed
            if matches(path, REVIEWED_GATES) or _lints_changed(repo, fork, path)
        ]
    except GitError as exc:
        message = f"cannot read base {revision!r}: {exc}"
        return RuleResult("U9", TITLE, [Finding("U9", ".", message, Status.UNMEASURED)])
    if all(config is _ABSENT for config in configs):  # the PR that enters the rules
        return RuleResult("U9", TITLE, [], notes)
    findings = []
    if any(config is None for config in configs):
        message = (
            f"{CONFIG_PATH} at the fork point or the base is unreadable or a symlink: its globs are not known "
            "(defaults used)"
        )
        findings.append(Finding("U9", CONFIG_PATH, message, Status.UNMEASURED))
    findings += _mixed(changed, Globs(trace.code, gates.paths, trace.tests), configs)
    return RuleResult("U9", TITLE, findings, notes)
