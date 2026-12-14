"""Test markers `spec: ABC-123.1`: found by plain text search in the configured test files (ADR 0005)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from maszynownia.common import Repo, TraceConfig, matches

_ID = r"[A-Z][A-Z0-9]*-\d+(?:\.\d+)?"
# `spec:` (any case) followed by one or more comma separated IDs; `openspec:` or `spec_x:` do not match.
MARKER = re.compile(rf"(?<![\w-])(?i:spec):[ \t]*({_ID}(?:[ \t]*,[ \t]*{_ID})*)")
_SPLIT = re.compile(r"[ \t]*,[ \t]*")


@dataclass(frozen=True)
class Marker:
    sid: str
    path: str
    line: int
    test: str | None  # name of the enclosing test definition, None when the marker is outside any test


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
        found.extend(Marker(sid, path, line, test) for sid in _SPLIT.split(match.group(1)))
    return found


def find_markers(repo: Repo, config: TraceConfig) -> list[Marker]:
    """All markers in the files matched by `[trace] tests`."""
    found = []
    for path in repo.files:
        if matches(path, config.tests):
            found.extend(markers_in(path, repo.read(path), config.test_def))
    return found
