"""The small change (ADR 0019): the mode line `MODE_LINE` in proposal.md, one acceptance for spec and plan.

The short path is taken only when everything about it can be read; in doubt the change is full or refused.
"""

from __future__ import annotations

import re

from maszynownia.common import Repo
from maszynownia.trace.acceptance import change_dir
from maszynownia.trace.specs import SpecDoc, parse_spec

SMALL_SCENARIOS = 8
# The value is the Polish word of the file format (ADR 0019), escaped because code is English.
MODE_LINE = "**Tryb**: ma\u0142a"
_MODE = re.compile(r"^ {0,3}(?:[-*+] +)?(?:\*\*|__) *tryb *(?:(?:\*\*|__) *)?:", re.IGNORECASE)
_CLASS = re.compile(r"^\s*(?:[-*+>] +)?(?:\*\*|__)? *klasa *(?:\*\*|__)? *:", re.IGNORECASE)
_SMALL_CLASS = re.compile(r"\*\*Klasa\*\*: Z[12]")
_FENCE = re.compile(r"^[ \t]*(`{3,}(?=[^`]*$)|~{3,})(.*)$")
_ANY_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_COMMENT = re.compile(r"<!--.*?-->")
_HEADING = re.compile(r"^ {0,3}##[ \t]+(.+?)[ \t]*$")
_DROPPED = re.compile(r"removed|renamed", re.IGNORECASE)
_SCENARIO = re.compile(r"^[ \t>]*####[ \t]+Scenario:", re.MULTILINE)
_KEPT = ("ADDED Requirements", "MODIFIED Requirements")


def _text(repo: Repo, path: str) -> str | None:
    """The file as strict UTF-8, None when it cannot be read."""
    try:
        return (repo.root / path).read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def _uncommented(line: str, comment: bool) -> tuple[str, bool]:
    """The line without its HTML comments (marked, so it no longer reads as an exact line), and the new state."""
    if comment:
        if "-->" not in line:
            return "", True
        line = "<!>" + line.split("-->", 1)[1]
    kept = _COMMENT.sub("<!>", line)
    if "<!--" in kept:
        return kept.split("<!--", 1)[0] + "<!>", True
    return kept, False


def _prose(text: str) -> list[str]:
    """Lines outside fenced code and HTML comments."""
    lines, fence, comment = [], "", False
    for line in text.splitlines():
        match = _FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
        elif match and not comment:
            fence = match[1]
        else:
            kept, comment = _uncommented(line, comment)
            lines.append(kept.rstrip())
    return lines


def _fences_unclear(text: str) -> bool:
    """A fence is left open, or the spec parser (which toggles on any fence line) sees other code than markdown does."""
    fence, toggled = "", False
    for line in text.splitlines():
        match = _FENCE.match(line)
        if _ANY_FENCE.match(line):
            toggled = not toggled
        if not fence and match:
            fence = match[1]
        elif fence and match and match[1].startswith(fence) and not match[2].strip():
            fence = ""
        if toggled != bool(fence):
            return True
    return bool(fence)


def _mode_lines(repo: Repo, change: str) -> list[str]:
    path = change_dir(change) + "proposal.md"
    text = _text(repo, path) if path in repo.files else None
    return [line for line in _prose(text or "") if _MODE.match(line)]


def is_small(repo: Repo, change: str) -> bool:
    lines = _mode_lines(repo, change)
    return bool(lines) and all(line == MODE_LINE for line in lines)


def mode_problems(repo: Repo, change: str) -> list[str]:
    """A `**Tryb**` line that says another value, so a typo does not change the path silently."""
    return [
        f"unknown mode line {line.strip()!r} in proposal.md: write exactly `{MODE_LINE}` or remove the line"
        for line in _mode_lines(repo, change)
        if line != MODE_LINE
    ]


def delta_paths(repo: Repo, change: str) -> list[str]:
    prefix = change_dir(change) + "specs/"
    return [path for path in repo.files if path.startswith(prefix) and path.endswith("/spec.md")]


def delta_docs(repo: Repo, change: str) -> list[SpecDoc]:
    """Deltas of a change, archived ones too (`load_specs` reads only the open ones)."""
    return [parse_spec(path, repo.read(path), change) for path in delta_paths(repo, change)]


def _headings(text: str) -> list[str]:
    """Every `##` heading, also one in code or a comment: a section that drops requirements must not hide."""
    return [match[1] for line in text.splitlines() if (match := _HEADING.match(line))]


def only_adds(repo: Repo, change: str) -> bool:
    """Every delta is readable and does nothing but add requirements."""
    for doc in delta_docs(repo, change):
        text = _text(repo, doc.path)
        if text is None or _fences_unclear(text):
            return False
        if any(_DROPPED.search(name) or "modified" in name.lower() for name in _headings(text)):
            return False
        if any(req.section != "ADDED Requirements" for req in doc.requirements):
            return False
    return True


def _class_problems(repo: Repo, change: str) -> list[str]:
    """Every line that reads as a class counts, also in code or a comment; the only one must be Z1 or Z2 in prose."""
    path = change_dir(change) + "proposal.md"
    text = _text(repo, path) if path in repo.files else None
    if text is None:
        return ["proposal.md is missing or not UTF-8"]
    found = [line.rstrip() for line in text.splitlines() if _CLASS.match(line)]
    if len(found) == 1 and _SMALL_CLASS.fullmatch(found[0]) and found[0] in _prose(text):
        return []
    return ["a small change has exactly one class line, `**Klasa**: Z1` or `**Klasa**: Z2` (Z3 takes the full path)"]


def _delta_problems(repo: Repo, doc: SpecDoc) -> list[str]:
    text = _text(repo, doc.path)
    if text is None or _fences_unclear(text):
        return [f"{doc.path} cannot be read reliably (not UTF-8, or unclear code fences)"]
    dropped = any(_DROPPED.search(name) for name in _headings(text))
    if dropped or any(req.section not in _KEPT for req in doc.requirements):
        return [f"{doc.path}: a small change only adds or modifies requirements (no REMOVED or RENAMED)"]
    return []


def small_problems(repo: Repo, change: str, docs: list[SpecDoc]) -> list[str]:
    """Why a small change may not take the short path."""
    problems = _class_problems(repo, change)
    own = [doc for doc in docs if doc.change == change]
    for doc in own:
        problems.extend(_delta_problems(repo, doc))
    # From the raw text, so an indented or quoted heading, which the spec parser skips, does not hide a scenario.
    count = sum(len(_SCENARIO.findall(_text(repo, doc.path) or "")) for doc in own)
    if count > SMALL_SCENARIOS:
        problems.append(f"{count} scenarios in the delta, a small change has at most {SMALL_SCENARIOS}")
    return problems
