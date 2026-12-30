"""`.masz/config.toml` of the checked repository: defaults plus what the repo extends."""

from __future__ import annotations

import posixpath
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_PATH = ".masz/config.toml"

DEFAULT_DOCS_ALLOW = (
    "docs/README.md",
    "docs/arch.md",
    "docs/arch/**",
    "docs/adr/README.md",
    "docs/adr/*.md",
    "docs/howto/**",
    "docs/reference/**",
    "docs/glossary.md",
    "docs/zmiany.md",
    "docs/roadmapa.md",
    "docs/business*.md",
    "docs/biznes/**",
)

# Matched against the words of each path segment (split on non-letters), case-insensitive.
DEFAULT_SCRATCH_WORDS = (
    "notatk*",
    "szkic*",
    "draft*",
    "todo*",
    "dziennik*",
    "wip",
    "scratch",
    "tmp",
)

# A test definition; group 1 is the test name (pytest functions, JS/TS `it(...)` / `test(...)` titles).
DEFAULT_TEST_DEF = (
    r"^[ \t]*(?:async[ \t]+)?def[ \t]+(test\w*)[ \t]*\(",
    r"\b(?:it|test)[ \t]*\([ \t]*['\"`]([^'\"`\n]*)",
)

JUNIT_MODES = ("required", "optional")

# Gate files (U9, ADR 0019): a closed list. A PR that changes one of them must not change code too, so a loosened gate
# is reviewed on its own (loosening = Z3). They are the CI pipelines, the config and pins of masz, what switches off the
# secret and vulnerability scans, and what produces the test results U4 stands on. `[gates] paths` adds globs; the
# defaults cannot be removed.
DEFAULT_GATES = (
    ".woodpecker.yaml",
    ".woodpecker.yml",
    ".woodpecker/**",
    ".github/workflows/**",
    ".gitlab-ci.yml",
    ".masz/config.toml",
    ".masz/wersje.toml",
    "**/.gitleaks.toml",
    "**/.gitleaksignore",
    "**/security-ignore.toml",
    "**/deny.toml",
    "**/.deny.toml",
    "**/.trivyignore*",
    "**/trivy.yaml",
    "**/.config/nextest.toml",
    "**/.cargo/config.toml",
    "**/.cargo/config",  # read by Cargo too, before config.toml
    "**/addons/gut/**",
    "**/gut_post_run.gd",
    "**/.gutconfig.json",
)

# The other control files: a change is not an error but a `note U9`, which the reviewer must settle. So are changed lint
# tables of Cargo.toml and pyproject.toml (LINT_TABLES in trace/separation.py).
REVIEWED_GATES = (
    "**/clippy.toml",
    "**/.clippy.toml",
    "**/rustfmt.toml",
    "**/.rustfmt.toml",
    "**/ruff*.toml",
    "**/.ruff*.toml",
    "**/mypy.ini",
    "**/.mypy.ini",
    "**/eslint.config.*",
    "**/eslint.standard.*",
    "**/.eslintrc*",
    "**/.markdownlint*",
    "**/standard.toml",
    "**/tests/docs.rs",
    "**/override.cfg",
    "**/gdlintrc",
    "**/.gdlintrc",
    "**/gdformatrc",
    "**/.gdformatrc",
)

_KEYS = {
    "layout": {"docs_allow", "scratch_words"},
    "trace": {"code", "tests", "junit", "test_def"},
    "repo": {"default_branch"},
    "gates": {"paths"},
    "architecture": {"enabled", "doc", "connections", "components_heading", "flow_heading"},
}

# A branch name usable as `origin/<name>`: no spaces, no leading `-` or `/`, no `..` or `//`, nothing after the end
# (git check-ref-format, simplified).
_BRANCH = re.compile(r"(?!-)(?!/)(?!.*\.\.)(?!.*//)[A-Za-z0-9._/-]+(?<![./])\Z")

# Tables that existed once and are gone on purpose: the error says why instead of a bare "unknown table".
_REMOVED = {
    "klasy": "[klasy] was removed by ADR 0014: the agent merges Z1-Z3 by itself after the reviews (ADR 0017), and "
    "what still needs the owner (customer production, steps only the owner can take) is never delegable; delete the "
    "table",
}


class ConfigError(Exception):
    """The config file is not valid TOML or has unknown or mistyped keys."""


@dataclass(frozen=True)
class LayoutConfig:
    docs_allow: tuple[str, ...] = DEFAULT_DOCS_ALLOW
    scratch_words: tuple[str, ...] = DEFAULT_SCRATCH_WORDS


@dataclass(frozen=True)
class TraceConfig:
    """Where code and tests live, and how strict the JUnit requirement is (rules U1-U7)."""

    code: tuple[str, ...] = ("src/**",)
    tests: tuple[str, ...] = ("tests/**",)
    junit: str = "required"
    test_def: tuple[str, ...] = DEFAULT_TEST_DEF


@dataclass(frozen=True)
class RepoConfig:
    """Repository facts the commands need: the default branch is the base of `masz check --base` without a value."""

    default_branch: str = "main"

    @property
    def default_base(self) -> str:
        return f"origin/{self.default_branch}"


@dataclass(frozen=True)
class GatesConfig:
    """Globs of the gate files that fail U9 next to code: the defaults plus `[gates] paths`."""

    paths: tuple[str, ...] = DEFAULT_GATES


@dataclass(frozen=True)
class ArchitectureConfig:
    """Rule L7: off unless the repo turns it on. The headings are matched by their beginning."""

    enabled: bool = False
    doc: str = "docs/arch.md"
    connections: str = "service.app.yaml"
    # Polish section names of the documentation this rule reads, escaped because code is English only.
    components_heading: str = "Sk\u0142adniki"
    flow_heading: str = "Przep\u0142yw"
    connections_explicit: bool = False  # the repo named the file, so it must be there


@dataclass(frozen=True)
class Config:
    layout: LayoutConfig = field(default_factory=LayoutConfig)
    trace: TraceConfig = field(default_factory=TraceConfig)
    repo: RepoConfig = field(default_factory=RepoConfig)
    gates: GatesConfig = field(default_factory=GatesConfig)
    architecture: ArchitectureConfig = field(default_factory=ArchitectureConfig)


def _strings(table: dict[str, object], name: str, key: str) -> tuple[str, ...] | None:
    if key not in table:
        return None
    value = table[key]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"[{name}] {key} must be a list of strings")
    return tuple(str(item) for item in value)


def _table(raw: dict[str, object], name: str) -> dict[str, object]:
    table = raw.get(name, {})
    if not isinstance(table, dict):
        raise ConfigError(f"[{name}] must be a table")
    unknown = sorted(set(table) - _KEYS[name])
    if unknown:
        raise ConfigError(f"unknown [{name}] keys: {', '.join(unknown)}")
    return table


def _layout(raw: dict[str, object]) -> LayoutConfig:
    table = _table(raw, "layout")
    return LayoutConfig(
        docs_allow=DEFAULT_DOCS_ALLOW + (_strings(table, "layout", "docs_allow") or ()),
        scratch_words=DEFAULT_SCRATCH_WORDS + (_strings(table, "layout", "scratch_words") or ()),
    )


def _trace(raw: dict[str, object]) -> TraceConfig:
    table = _table(raw, "trace")
    default = TraceConfig()
    junit = table.get("junit", default.junit)
    if junit not in JUNIT_MODES:
        raise ConfigError(f"[trace] junit must be one of {', '.join(JUNIT_MODES)}")
    test_def = _strings(table, "trace", "test_def")
    for pattern in test_def or ():
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            raise ConfigError(f"[trace] test_def {pattern!r}: {exc}") from exc
        if compiled.groups < 1:
            raise ConfigError(f"[trace] test_def {pattern!r} needs a group capturing the test name")
    code = _strings(table, "trace", "code")
    tests = _strings(table, "trace", "tests")
    return TraceConfig(
        code=default.code if code is None else code,
        tests=default.tests if tests is None else tests,
        junit=str(junit),
        test_def=test_def or default.test_def,
    )


def _repo(raw: dict[str, object]) -> RepoConfig:
    table = _table(raw, "repo")
    branch = table.get("default_branch", RepoConfig.default_branch)
    if not isinstance(branch, str) or not _BRANCH.match(branch):
        raise ConfigError('[repo] default_branch must be a branch name, e.g. "main"')
    return RepoConfig(default_branch=branch)


def _gates(raw: dict[str, object]) -> GatesConfig:
    table = _table(raw, "gates")
    return GatesConfig(paths=DEFAULT_GATES + (_strings(table, "gates", "paths") or ()))


def _architecture(raw: dict[str, object]) -> ArchitectureConfig:
    table = _table(raw, "architecture")
    default = ArchitectureConfig()
    enabled = table.get("enabled", default.enabled)
    if not isinstance(enabled, bool):
        raise ConfigError("[architecture] enabled must be true or false")

    def text(key: str, fallback: str) -> str:
        value = table.get(key, fallback)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"[architecture] {key} must be a non-empty string")
        return value

    def path(key: str, fallback: str) -> str:
        value = posixpath.normpath(text(key, fallback).replace("\\", "/"))
        if value == "." or value.startswith(("/", "../")) or value == ".." or value[1:2] == ":":
            raise ConfigError(f"[architecture] {key} must be a file path inside the repository")
        return value

    return ArchitectureConfig(
        enabled=enabled,
        doc=path("doc", default.doc),
        connections=path("connections", default.connections),
        components_heading=text("components_heading", default.components_heading),
        flow_heading=text("flow_heading", default.flow_heading),
        connections_explicit="connections" in table,
    )


def parse_architecture(text: str) -> ArchitectureConfig:
    """Only `[architecture]` of a config text, so an older revision with other tables since removed stays readable."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(str(exc)) from exc
    return _architecture(raw)


def load_config(root: Path) -> Config:
    """Load the repo config; a missing file means defaults, a broken one raises ConfigError."""
    path = root / CONFIG_PATH
    if not path.is_file():
        return Config()
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError(str(exc)) from exc
    return parse_config(text)


def parse_config(text: str) -> Config:
    """The config from the text of `.masz/config.toml` (ConfigError when broken)."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(str(exc)) from exc
    removed = sorted(set(raw) & set(_REMOVED))
    if removed:
        raise ConfigError(_REMOVED[removed[0]])
    unknown = sorted(set(raw) - set(_KEYS))
    if unknown:
        raise ConfigError(f"unknown tables: {', '.join(unknown)}")
    return Config(
        layout=_layout(raw), trace=_trace(raw), repo=_repo(raw), gates=_gates(raw), architecture=_architecture(raw)
    )
