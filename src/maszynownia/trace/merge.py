"""A delta applied to a main spec (ADR 0019): REMOVED, then MODIFIED in place, then ADDED at the end.

A requirement is found by its `**ID**:`, without one by its name. Lines the delta does not touch stay byte for byte,
line endings included. Anything the merge cannot read for certain is refused instead of guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from maszynownia.trace.small import fences_unclear, prose
from maszynownia.trace.specs import DELTA_SECTIONS, parse_spec

ADDED, MODIFIED, REMOVED, _ = DELTA_SECTIONS
_BLOCK_END = re.compile(r"^#{1,3}[ \t]")
_SECTION_END = re.compile(r"^#{1,2}[ \t]")
_HEADING = re.compile(r"^ {0,3}#{2,3}(?:[ \t]|$)")
_DELTA_HEADING = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_REQUIREMENTS = re.compile(r"^##[ \t]+Requirements[ \t]*$")
_FENCE = re.compile(r"^[ \t]*(```|~~~)")


class MergeError(Exception):
    """The delta cannot be applied to the main spec."""


@dataclass
class Block:
    """One requirement: lines `start` to `end` (the next heading of level 1-3), blank separators included."""

    rid: str | None
    name: str
    section: str
    start: int
    end: int


def _outside_fences(lines: list[str]) -> list[bool]:
    flags, fenced = [], False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
        flags.append(not fenced)
    return flags


def _next_heading(lines: list[str], start: int, heading: re.Pattern[str]) -> int:
    free = _outside_fences(lines)
    return next((n for n in range(start + 1, len(lines)) if free[n] and heading.match(lines[n])), len(lines))


def requirement_blocks(text: str) -> list[Block]:
    lines = text.splitlines()
    return [
        Block(req.rid, req.name, req.section, req.line - 1, _next_heading(lines, req.line - 1, _BLOCK_END))
        for req in parse_spec("", text, None).requirements
    ]


def block_lines(text: str, block: Block) -> list[str]:
    """Lines of the block without line endings and trailing blank lines."""
    lines = text.splitlines()[block.start : block.end]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def same_requirement(block: Block, rid: str | None, name: str) -> list[bool]:
    """Whether the block is the one with this ID, and whether it is the one of this name that has no ID."""
    if rid is None:
        return [False, block.name == name]
    return [block.rid == rid, block.rid is None and block.name == name]


def _find(text: str, rid: str | None, name: str) -> list[Block]:
    blocks = requirement_blocks(text)
    by_id = [b for b in blocks if same_requirement(b, rid, name)[0]]
    return by_id or [b for b in blocks if same_requirement(b, rid, name)[1]]


def _only(text: str, block: Block, operation: str) -> Block:
    found = _find(text, block.rid, block.name)
    label = block.rid or block.name
    if len(found) != 1:
        count = "no" if not found else "more than one"
        raise MergeError(f"{operation}: {count} requirement {label!r} in the main spec")
    return found[0]


def _readable(text: str, what: str) -> None:
    """Refuse code fences the parser and markdown read differently, and headings hidden in comments."""
    if fences_unclear(text):
        raise MergeError(f"{what}: unclear code fences")
    free = _outside_fences(text.splitlines())
    written = sum(1 for line, out in zip(text.splitlines(), free, strict=True) if out and _HEADING.match(line))
    if written != sum(1 for line in prose(text) if _HEADING.match(line)):
        raise MergeError(f"{what}: a heading inside an HTML comment")


def _check_sections(delta: str, blocks: list[Block]) -> None:
    lines = delta.splitlines()
    free = _outside_fences(lines)
    used = {block.start for block in blocks}
    section = ""
    for number, line in enumerate(lines):
        if not free[number]:
            continue
        if (match := _DELTA_HEADING.match(line)) is not None:
            section = match[1]
            if "renamed" in section.lower():
                raise MergeError("RENAMED is not supported: archive this change with `openspec archive`")
            if section not in DELTA_SECTIONS and re.search("added|modified|removed", section, re.IGNORECASE):
                raise MergeError(f"unknown section {section!r}: write it as in OpenSpec")
            if section in DELTA_SECTIONS and not any(block.section == section for block in blocks):
                raise MergeError(f"section {section!r} has no `### Requirement:`")
        elif section in DELTA_SECTIONS and line.startswith("###") and line[3:4] != "#" and number not in used:
            raise MergeError(f"line {number + 1}: not a `### Requirement:` heading")
    if stray := [block.name for block in blocks if block.section not in DELTA_SECTIONS]:
        raise MergeError(f"requirement {stray[0]!r} is outside ADDED, MODIFIED and REMOVED")
    if not blocks:
        raise MergeError("no requirement to add, modify or remove")


def _operations(delta: str) -> list[Block]:
    """Requirement blocks of a delta in the order they are applied."""
    _readable(delta, "delta")
    blocks = requirement_blocks(delta)
    _check_sections(delta, blocks)
    keys = [(block.section, block.rid or block.name) for block in blocks]
    if len(set(keys)) != len(keys):
        raise MergeError("the delta names one requirement twice in a section")
    order = (REMOVED, MODIFIED, ADDED)
    return sorted(blocks, key=lambda block: order.index(block.section))


def _eol(line: str) -> str:
    return line[len(line.rstrip("\r\n")) :]


def _remove(lines: list[str], found: Block) -> list[str]:
    start = found.start
    if found.end == len(lines):
        while start and not lines[start - 1].strip():
            start -= 1
    return lines[:start] + lines[found.end :]


def _replace(lines: list[str], found: Block, new: list[str], eol: str) -> list[str]:
    end = found.end
    while not lines[end - 1].strip():
        end -= 1
    ending = _eol(lines[end - 1])
    return lines[: found.start] + [line + eol for line in new[:-1]] + [new[-1] + ending] + lines[end:]


def _append(lines: list[str], new: list[str], eol: str) -> list[str]:
    """Insert a block after the last line of `## Requirements`."""
    free = _outside_fences(lines)
    heads = [n for n, line in enumerate(lines) if free[n] and _REQUIREMENTS.match(line.rstrip("\r\n"))]
    if len(heads) != 1:
        raise MergeError("the main spec needs exactly one `## Requirements`")
    end = _next_heading(lines, heads[0], _SECTION_END)
    at = end
    while not lines[at - 1].strip():
        at -= 1
    before = lines[:at]
    if not _eol(before[-1]):
        before[-1] += eol
    after = lines[at:]
    if after and after[0].strip():
        after = [eol, *after]
    return [*before, eol, *(line + eol for line in new), *after]


def _apply(main: str, delta: str, block: Block) -> str:
    lines = main.splitlines(keepends=True)
    eol = next((_eol(line) for line in lines if _eol(line)), "\n")
    new = block_lines(delta, block)
    if block.section == ADDED:
        same_name = [b for b in requirement_blocks(main) if b.name == block.name]
        if _find(main, block.rid, block.name) or same_name:
            raise MergeError(f"ADDED: requirement {block.rid or block.name!r} is already in the main spec")
        return "".join(_append(lines, new, eol))
    found = _only(main, block, block.section.split()[0])
    if block.section == REMOVED:
        return "".join(_remove(lines, found))
    if found.rid and not block.rid:
        raise MergeError(f"MODIFIED: {block.name!r} lacks its `**ID**: {found.rid}` line")
    return "".join(_replace(lines, found, new, eol))


def _new_spec(delta: str, blocks: list[Block], cel: tuple[str, str]) -> str:
    if any(block.section != ADDED for block in blocks):
        raise MergeError("a new capability only takes ADDED requirements")
    capability, purpose = cel
    head = f"# {capability} Specification\n\n## Purpose\n\n{purpose}\n\n## Requirements\n"
    return head + "".join("\n" + "\n".join(block_lines(delta, block)) + "\n" for block in blocks)


def changed_requirements(delta: str, before: str, now: str) -> list[str]:
    """Requirements the delta modifies or removes whose block in the main spec is not the same in both texts."""
    changed = []
    for block in _operations(delta):
        if block.section != ADDED:
            then, today = (
                [block_lines(text, found) for found in _find(text, block.rid, block.name)] for text in (before, now)
            )
            if then != today:
                changed.append(block.rid or block.name)
    return changed


def merge(main: str | None, delta: str, cel: tuple[str, str] | None) -> str:
    """The main spec with the delta applied; for a new capability (`main` None) `cel` is (capability, purpose)."""
    blocks = _operations(delta)
    if main is None:
        if cel is None:
            raise MergeError("a new capability needs its purpose (--cel)")
        return _new_spec(delta, blocks, cel)
    if cel is not None:
        raise MergeError(f"capability {cel[0]!r} already has a main spec, --cel is only for a new one")
    _readable(main, "main spec")
    for block in blocks:
        main = _apply(main, delta, block)
    return main
