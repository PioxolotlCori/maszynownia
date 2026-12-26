"""Test markers `spec: ABC-123.1`: found by plain text search in the configured test files (ADR 0005)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_ID = r"[A-Z][A-Z0-9]*-\d+(?:\.\d+)?"
# `spec:` (any case) followed by one or more comma separated IDs; `openspec:` or `spec_x:` do not match.
MARKER = re.compile(rf"(?<![\w-])(?i:spec):[ \t]*({_ID}(?:[ \t]*,[ \t]*{_ID})*)")
SPLIT = re.compile(r"[ \t]*,[ \t]*")


@dataclass(frozen=True)
class RustExpect:
    """The one nextest case a Rust test must have: test binary and full name, plus why it cannot pass at all."""

    binary: str = ""
    name: str = ""
    ignored: bool = False
    duplicate: bool = False  # another test definition has the same expected case
    problem: str = ""


@dataclass(frozen=True)
class GodotExpect:
    """The one GUT case a GDScript test must have: script (with the inner class) and name, or why it cannot pass."""

    classname: str = ""
    name: str = ""
    problem: str = ""


@dataclass(frozen=True)
class Marker:
    sid: str
    path: str
    line: int
    test: str | None  # name of the enclosing test definition, None when the marker is outside any test
    rust: RustExpect | None = None  # set for `.rs` files (exact case matching, ADR 0002)
    godot: GodotExpect | None = None  # set for `.gd` files (exact case matching, ADR 0018)


def _test_starts(text: str, patterns: tuple[str, ...]) -> list[tuple[int, str]]:
    starts = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.MULTILINE):
            starts.append((match.start(), match.group(1)))
    return sorted(starts)


def _enclosing(starts: list[tuple[int, str]], offset: int) -> str | None:
    name = None
    for start, test in starts:
        if start > offset:
            break
        name = test
    return name


def markers_in(path: str, text: str, patterns: tuple[str, ...]) -> list[Marker]:
    """Markers of one file; each belongs to the nearest test definition above it."""
    starts = _test_starts(text, patterns)
    found: list[Marker] = []
    for match in MARKER.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        test = _enclosing(starts, match.start())
        found.extend(Marker(sid, path, line, test) for sid in SPLIT.split(match.group(1)))
    return found
