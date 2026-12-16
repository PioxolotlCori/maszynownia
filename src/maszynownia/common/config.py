"""`.masz/config.toml` of the checked repository: defaults plus what the repo extends."""

from __future__ import annotations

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
    "docs/specs/**",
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

# K3 triggers (ADR 0007). The owner may let the agent merge K3 changes whose triggers are all delegable without
# asking; the rest always need explicit owner consent (D3, ADR 0011), so the config cannot delegate them.
K3_DELEGABLE = ("bramki", "ci", "wdrozenie")
K3_NEVER_DELEGABLE = ("sekrety", "siec", "uprawnienia", "dane_uzytkownika", "migracje")

_KEYS = {
    "layout": {"docs_allow", "scratch_words"},
    "trace": {"code", "tests", "junit", "test_def"},
    "klasy": {"agent_scala_k3"},
}


class ConfigError(Exception):
    """The config file is not valid TOML or has unknown or mistyped keys."""


@dataclass(frozen=True)
class LayoutConfig:
    docs_allow: tuple[str, ...] = DEFAULT_DOCS_ALLOW
    scratch_words: tuple[str, ...] = DEFAULT_SCRATCH_WORDS


@dataclass(frozen=True)
class TraceConfig:
    """Where code and tests live, and how strict the JUnit requirement is (rules U1-U6)."""

    code: tuple[str, ...] = ("src/**",)
    tests: tuple[str, ...] = ("tests/**",)
    junit: str = "required"
    test_def: tuple[str, ...] = DEFAULT_TEST_DEF


@dataclass(frozen=True)
class ClassesConfig:
    """K3 triggers whose changes the agent merges without asking after green CI and a K3 review (ADR 0007, 0011)."""

    agent_merges_k3: tuple[str, ...] = ()


@dataclass(frozen=True)
class Config:
    layout: LayoutConfig = field(default_factory=LayoutConfig)
    trace: TraceConfig = field(default_factory=TraceConfig)
    classes: ClassesConfig = field(default_factory=ClassesConfig)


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


def _classes(raw: dict[str, object]) -> ClassesConfig:
    triggers = _strings(_table(raw, "klasy"), "klasy", "agent_scala_k3") or ()
    for trigger in triggers:
        if trigger in K3_NEVER_DELEGABLE:
            raise ConfigError(
                f"[klasy] agent_scala_k3: {trigger!r} is never delegable, "
                "it needs explicit owner consent (D3, ADR 0011)"
            )
        if trigger not in K3_DELEGABLE:
            raise ConfigError(f"[klasy] agent_scala_k3: unknown trigger {trigger!r}, one of {', '.join(K3_DELEGABLE)}")
    return ClassesConfig(agent_merges_k3=triggers)


def load_config(root: Path) -> Config:
    """Load the repo config; a missing file means defaults, a broken one raises ConfigError."""
    path = root / CONFIG_PATH
    if not path.is_file():
        return Config()
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(str(exc)) from exc
    unknown = sorted(set(raw) - set(_KEYS))
    if unknown:
        raise ConfigError(f"unknown tables: {', '.join(unknown)}")
    return Config(layout=_layout(raw), trace=_trace(raw), classes=_classes(raw))
