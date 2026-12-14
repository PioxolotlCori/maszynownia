"""`.masz/config.toml` of the checked repository: defaults plus what the repo extends."""

from __future__ import annotations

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

_LAYOUT_KEYS = {"docs_allow", "scratch_words"}


class ConfigError(Exception):
    """The config file is not valid TOML or has unknown or mistyped keys."""


@dataclass(frozen=True)
class LayoutConfig:
    docs_allow: tuple[str, ...] = DEFAULT_DOCS_ALLOW
    scratch_words: tuple[str, ...] = DEFAULT_SCRATCH_WORDS


@dataclass(frozen=True)
class Config:
    layout: LayoutConfig = field(default_factory=LayoutConfig)


def _strings(table: dict[str, object], key: str) -> tuple[str, ...]:
    value = table.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"[layout] {key} must be a list of strings")
    return tuple(str(item) for item in value)


def _layout(raw: dict[str, object]) -> LayoutConfig:
    table = raw.get("layout", {})
    if not isinstance(table, dict):
        raise ConfigError("[layout] must be a table")
    unknown = sorted(set(table) - _LAYOUT_KEYS)
    if unknown:
        raise ConfigError(f"unknown [layout] keys: {', '.join(unknown)}")
    return LayoutConfig(
        docs_allow=DEFAULT_DOCS_ALLOW + _strings(table, "docs_allow"),
        scratch_words=DEFAULT_SCRATCH_WORDS + _strings(table, "scratch_words"),
    )


def load_config(root: Path) -> Config:
    """Load the repo config; a missing file means defaults, a broken one raises ConfigError."""
    path = root / CONFIG_PATH
    if not path.is_file():
        return Config()
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(str(exc)) from exc
    return Config(layout=_layout(raw))
