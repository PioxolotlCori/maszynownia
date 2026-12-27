"""Relative links in markdown: rewritten when a file or a requirement block moves, compared by what they point at."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable
from urllib.parse import quote, unquote

_TARGET = re.compile(r"(\]\([ \t]*|^ {0,3}\[[^\]\n]+\]:[ \t]*)(<[^<>\n]+>|[^\s()<>]+)")
_CODE_SPAN = re.compile(r"(`+[^`]*`+)")
_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def resolve(directory: str, target: str) -> str | None:
    """The repo path a relative link of a file in `directory` points at; None for other links and outside the repo."""
    path = target.strip("<>").partition("#")[0]
    if not path or path.startswith("/") or _SCHEME.match(path):
        return None
    found = posixpath.normpath(posixpath.join(directory, unquote(path)))
    return None if found == ".." or found.startswith("../") else found


def map_links(text: str, change: Callable[[str], str]) -> str:
    """Every link target outside code replaced by `change(target)`; everything else stays byte for byte."""
    lines, fenced = [], False
    for line in text.splitlines(keepends=True):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            parts = _CODE_SPAN.split(line)
            parts[::2] = [_TARGET.sub(lambda match: match[1] + change(match[2]), part) for part in parts[::2]]
            lines.append("".join(parts))
            continue
        lines.append(line)
    return "".join(lines)


def _written(target: str, path: str, directory: str) -> str:
    """`target` pointing at `path` from `directory`, in the style it was written in."""
    old, mark, fragment = target.strip("<>").partition("#")
    new = posixpath.relpath(path, directory or ".")
    if old.endswith("/"):
        new += "/"
    if "%" in old or (" " in new and not target.startswith("<")):
        new = quote(new, safe="/.-_~")
    return f"<{new}{mark}{fragment}>" if target.startswith("<") else new + mark + fragment


def retarget(text: str, old: str, new: str, moved: Callable[[str], str], exists: Callable[[str], bool]) -> str:
    """Links of a text read in directory `old` and written to `new`, when `moved` gives where each target goes.

    A link whose target does not exist from `old` is left as written.
    """

    def change(target: str) -> str:
        found = resolve(old, target)
        if found is None or not exists(found) or resolve(new, target) == moved(found):
            return target
        return _written(target, moved(found), new)

    return map_links(text, change)


def pointed(text: str, directory: str) -> str:
    """The text with each relative link replaced by the repo path it points at."""

    def change(target: str) -> str:
        found = resolve(directory, target)
        return target if found is None else f"/{found}#{target.strip('<>').partition('#')[2]}"

    return map_links(text, change)
