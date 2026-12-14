"""Path globs with `**` (any depth) and `*` (one path segment), matched against repo-relative POSIX paths."""

from __future__ import annotations

import glob
import re
from collections.abc import Iterable
from functools import cache


@cache
def _compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(glob.translate(pattern, recursive=True, include_hidden=True))


def matches(path: str, patterns: Iterable[str]) -> bool:
    """True when `path` matches any of `patterns`."""
    return any(_compiled(pattern).match(path) for pattern in patterns)
