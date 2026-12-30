"""The fenced diagram blocks of a markdown file, each with the headings it stands under."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*(.*)$")
_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$")
_UNDERLINE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_PARAGRAPH = re.compile(r"^ {0,3}[^\s#>|*+\-`~<]")
_CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+\1")
_COMMENT = re.compile(r"<!--.*?-->")


class MarkdownError(Exception):
    """A fence or an HTML comment is never closed, so the sections cannot be told apart."""


@dataclass(frozen=True)
class Block:
    """One ```mermaid block and the headings above it as (level, text), outermost first."""

    body: str
    headings: tuple[tuple[int, str], ...]

    def under(self, prefix: str) -> bool:
        """True inside a section (level 2 or deeper) whose heading starts with `prefix`, subsections included."""
        wanted = prefix.casefold()
        return any(level > 1 and text.casefold().startswith(wanted) for level, text in self.headings)


@dataclass
class _Scan:
    blocks: list[Block] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    body: list[str] = field(default_factory=list)
    fence: str = ""  # the opening fence while inside one
    mermaid: bool = False
    comment: bool = False
    previous: str = ""  # the last prose line, the title of an underlined heading

    def heading(self, level: int, text: str) -> None:
        while self.headings and self.headings[-1][0] >= level:
            self.headings.pop()
        self.headings.append((level, text.strip().rstrip("#").strip().lstrip("*_` ")))

    def inside_fence(self, line: str) -> None:
        match = _FENCE.match(line)
        if match and match[1].startswith(self.fence) and not match[2].strip():
            if self.mermaid:
                self.blocks.append(Block("\n".join(self.body), tuple(self.headings)))
            self.fence = ""
            return
        self.body.append(line)

    def prose(self, line: str) -> None:
        if self.comment:
            if "-->" not in line:
                return
            line, self.comment = line.split("-->", 1)[1], False
        fence = _FENCE.match(line)
        # CommonMark: a backtick fence has no backtick after it, so ```x``` is inline code
        if fence and not (fence[1].startswith("`") and "`" in fence[2]):
            self.fence, self.body, self.previous = fence[1], [], ""
            self.mermaid = fence[2].split()[:1] == ["mermaid"]
            return
        visible = _COMMENT.sub("", _CODE_SPAN.sub("code", line))
        if "<!--" in visible:
            visible, self.comment = visible.split("<!--", 1)[0], True
        heading, underline = _HEADING.match(visible), _UNDERLINE.match(visible)
        if heading:
            self.heading(len(heading[1]), heading[2] or "")
        elif underline and _PARAGRAPH.match(self.previous):
            self.heading(1 if underline[1].startswith("=") else 2, self.previous)
        self.previous = "" if heading or underline else visible


def mermaid_blocks(text: str) -> list[Block]:
    """Every mermaid block outside HTML comments (MarkdownError when a fence or comment stays open)."""
    scan = _Scan()
    for line in text.splitlines():
        if scan.fence:
            scan.inside_fence(line)
        else:
            scan.prose(line)
    if scan.fence or scan.comment:
        raise MarkdownError(f"a {'code fence' if scan.fence else 'HTML comment'} is never closed")
    return scan.blocks
