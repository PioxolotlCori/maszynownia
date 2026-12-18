"""A small Rust source scanner: test functions with their inline module path, attributes and source span.

Enough of Rust's lexical rules to find items reliably: line and nested block comments, strings (also raw and byte
strings), char literals versus lifetimes, attributes over several lines or several on one line. It does not parse
expressions; it tracks braces to know which `mod name { ... }` and which test body a position is in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# `#[test]`, `#[tokio::test]`, `#[sqlx::test(...)]`; not `#[cfg(test)]` or `#[test_case]`.
_TEST_ATTR = re.compile(r"^(?:\w+\s*::\s*)*test\b(?!\w)")
# `#[ignore]`, `#[ignore = "why"]`, and a conditional `#[cfg_attr(..., ignore)]` (counted as ignored).
_IGNORE_ATTR = re.compile(r"^ignore\b|^cfg_attr\s*\(.*\bignore\b", re.DOTALL)
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_RAW = re.compile(r'b?r(#*)"')
# Words between attributes and `fn` / `mod` that keep the attributes pending.
_QUALIFIERS = frozenset({"pub", "crate", "in", "super", "self", "async", "unsafe", "const", "extern"})


@dataclass(frozen=True)
class RustTest:
    """A test function: name, inline modules around it in its file, static `#[ignore]`, span and `fn` line."""

    name: str
    modules: tuple[str, ...]
    ignored: bool
    start: int  # first comment line directly above its attributes
    end: int  # closing brace of its body
    line: int


@dataclass
class _Item:
    attrs: list[str] = field(default_factory=list)
    start: int = -1


@dataclass
class _Frame:
    kind: str  # "mod", "fn" or "block"
    name: str = ""
    test: RustTest | None = None


class _Scanner:
    def __init__(self, text: str) -> None:
        self.text = text
        self.i = 0
        self.stack: list[_Frame] = []
        self.item = _Item()
        self.opening: _Frame | None = None  # the frame the next `{` opens (after `mod x` or `fn x(...)`)
        self.nest = 0  # ( and [ depth: a `;` inside them (`-> [u8; 3]`) does not end a signature
        self.tests: list[RustTest] = []

    def run(self) -> list[RustTest]:
        while self.i < len(self.text):
            if not self._trivia():
                self._token()
        return self.tests

    def _trivia(self) -> bool:
        """Skip whitespace, comments, strings and char literals; True when something was skipped."""
        text, i = self.text, self.i
        if text[i].isspace():
            self.i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i)
            self.i = len(text) if end < 0 else end
        elif text.startswith("/*", i):
            self.i = _block_comment_end(text, i)
        elif text[i] == '"' or (text[i] == "b" and text.startswith('b"', i)):
            self.i = _string_end(text, text.index('"', i))
        elif (raw := _RAW.match(text, i)) is not None and (i == 0 or not _is_word_char(text[i - 1])):
            close = '"' + raw.group(1)
            end = text.find(close, raw.end())
            self.i = len(text) if end < 0 else end + len(close)
        elif text[i] == "'":
            self.i = _char_end(text, i)
        else:
            return False
        return True

    def _token(self) -> None:
        text, i = self.text, self.i
        if text.startswith("#[", i) or text.startswith("#![", i):
            self._attribute()
        elif (word := _WORD.match(text, i)) is not None:
            self.i = word.end()
            self._word(word.group())
        else:
            self.i += 1
            self._punct(text[i])

    def _attribute(self) -> None:
        inner = self.text.startswith("#!", self.i)
        start = self.i
        open_at = self.text.index("[", self.i)
        self.i = _bracket_end(self.text, open_at)
        if not inner:
            if self.item.start < 0:
                self.item.start = start
            self.item.attrs.append(" ".join(self.text[open_at + 1 : self.i - 1].split()))

    def _word(self, word: str) -> None:
        if word == "mod":
            name = self._next_word()
            self.opening = _Frame("mod", name)
            self.item = _Item()
        elif word == "fn":
            self._function(self._next_word())
        elif word not in _QUALIFIERS:
            self.item = _Item()

    def _function(self, name: str) -> None:
        test = None
        if any(_TEST_ATTR.match(attr) for attr in self.item.attrs):
            ignored = any(_IGNORE_ATTR.match(attr) for attr in self.item.attrs)
            modules = tuple(frame.name for frame in self.stack if frame.kind == "mod")
            start = _comments_above(self.text, self.item.start)
            line = self.text.count("\n", 0, self.i) + 1
            test = RustTest(name, modules, ignored, start, -1, line)
        self.opening = _Frame("fn", name, test)
        self.item = _Item()

    def _punct(self, char: str) -> None:
        if char in "([":
            self.nest += 1
        elif char in ")]":
            self.nest = max(0, self.nest - 1)
        elif char == "{":
            self.stack.append(self.opening or _Frame("block"))
            self.opening, self.nest = None, 0
        elif char == "}":
            frame = self.stack.pop() if self.stack else _Frame("block")
            if frame.test is not None:
                self.tests.append(_ended(frame.test, self.i))
        elif char == ";" and self.nest == 0:
            self.opening = None
        if char in "{}" or (char == ";" and self.nest == 0):
            self.item = _Item()

    def _next_word(self) -> str:
        while self.i < len(self.text) and self._trivia():
            pass
        word = _WORD.match(self.text, self.i)
        if word is None:
            return ""
        self.i = word.end()
        return word.group()


def _ended(test: RustTest, end: int) -> RustTest:
    return RustTest(test.name, test.modules, test.ignored, test.start, end, test.line)


def _is_word_char(char: str) -> bool:
    return char.isalnum() or char == "_"


def _block_comment_end(text: str, i: int) -> int:
    depth, i = 1, i + 2
    while i < len(text) and depth:
        if text.startswith("/*", i):
            depth, i = depth + 1, i + 2
        elif text.startswith("*/", i):
            depth, i = depth - 1, i + 2
        else:
            i += 1
    return i


def _string_end(text: str, quote: int) -> int:
    i = quote + 1
    while i < len(text) and text[i] != '"':
        i += 2 if text[i] == "\\" else 1
    return i + 1


def _char_end(text: str, i: int) -> int:
    """A char literal (`'a'`, `'\\n'`, `'\\u{1F600}'`) ends after its closing quote; a lifetime (`'a`) is one char."""
    if text.startswith("\\", i + 1):
        end = text.find("'", i + 3)
        return len(text) if end < 0 else end + 1
    if i + 2 < len(text) and text[i + 2] == "'":
        return i + 3
    return i + 1


def _bracket_end(text: str, open_at: int) -> int:
    """Index after the `]` matching the `[` at `open_at` (strings inside are skipped)."""
    depth, i = 0, open_at
    while i < len(text):
        char = text[i]
        if char == '"':
            i = _string_end(text, i)
            continue
        depth += {"[": 1, "]": -1}.get(char, 0)
        i += 1
        if depth == 0:
            return i
    return i


def _comments_above(text: str, start: int) -> int:
    """Move `start` (a line with attributes) up over the comment-only lines directly above it."""
    line_start = text.rfind("\n", 0, start) + 1
    while line_start > 0:
        previous = text.rfind("\n", 0, line_start - 1) + 1
        if not text[previous : line_start - 1].strip().startswith("//"):
            break
        line_start = previous
    return line_start


def scan_tests(text: str) -> list[RustTest]:
    """Test functions of one Rust source file, in order of their closing braces."""
    return _Scanner(text).run()
