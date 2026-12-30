"""A reader for the part of YAML that service manifests use (the standard library has none).

Understood: block and flow mappings and sequences, plain, quoted and block scalars, comments. Every scalar stays a
string (`null` and `~` give None). Anchors, aliases, tags, directives, more documents and anything unexpected raise
YamlError: a file is read whole or not at all.
"""

from __future__ import annotations

import re

_KEY = re.compile(r"""(?P<key>"[^"\\]*"|'[^']*'|[^\s:#"'\[\]{}&*!|>%@`?,-][^:#]*?)[ \t]*:(?:[ \t]+|$)(?P<rest>.*)""")
_BLOCK_HEADER = re.compile(r"[|>][+-]?[1-9]?[+-]?(?:[ \t]+#.*)?[ \t]*")
_FLOW_GAP = re.compile(r"(?:\s+|(?<!\S)#[^\n]*)*")
_FLOW_PLAIN = re.compile(r"(?:[^,\[\]{}\n:#]|:(?![\s,\[\]{}]|$)|(?<!\s)#)+")
_QUOTED = {'"': re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL), "'": re.compile(r"'(?:[^']|'')*'")}
MAX_DEPTH = 50  # deeper nesting is no manifest
_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/", " ": " "}

type Value = str | list[Value] | dict[str, Value] | None


class YamlError(Exception):
    """The text is outside the understood subset."""


class _IncompleteError(Exception):
    """A flow collection or quoted scalar goes on in the next line."""


def _is_dash(content: str) -> bool:
    return content == "-" or content.startswith("- ")


def _scalar(text: str) -> str | None:
    return None if text in ("", "~", "null", "Null", "NULL") else text


def _plain(text: str) -> str:
    content = re.split(r"(?:^|[ \t])#", text, maxsplit=1)[0].strip()
    if ": " in content or content.endswith(":"):
        raise YamlError(f"`:` inside an unquoted value: {content!r}")
    return content


def _unescape(match: re.Match[str]) -> str:
    if match[1] not in _ESCAPES:
        raise YamlError(f"unsupported escape \\{match[1]!r}")
    return _ESCAPES[match[1]]


def _gap(text: str, position: int) -> int:
    match = _FLOW_GAP.match(text, position)
    end = match.end() if match else position
    if end >= len(text):
        raise _IncompleteError
    return end


def _flow(text: str, position: int, depth: int = 0) -> tuple[Value, int]:
    """One value of a flow context starting at `position`; returns it and where it ends."""
    position = _gap(text, position)
    first = text[position]
    if first in "[{":
        if depth >= MAX_DEPTH:
            raise YamlError("nested too deeply")
        return _flow_collection(text, position, depth + 1)
    if first in _QUOTED:
        match = _QUOTED[first].match(text, position)
        if match is None:
            raise _IncompleteError
        inner = match[0][1:-1]
        inner = re.sub(r"\\(.)", _unescape, inner) if first == '"' else inner.replace("''", "'")
        return inner, match.end()
    plain = _FLOW_PLAIN.match(text, position)
    if plain is None or first in "&*!|>%@`":
        raise YamlError(f"unsupported value: {text[position : position + 20]!r}")
    return _scalar(plain[0].strip()), plain.end()


def _flow_collection(text: str, position: int, depth: int) -> tuple[Value, int]:
    closer = "]" if text[position] == "[" else "}"
    items: list[Value] = []
    pairs: dict[str, Value] = {}
    position = _gap(text, position + 1)
    while text[position] != closer:
        item, position = _flow(text, position, depth)
        position = _gap(text, position)
        if closer == "]":
            items.append(item)
        else:
            if not isinstance(item, str) or item in pairs or item == "<<" or text[position] != ":":
                raise YamlError(f"a flow mapping needs `key: value` with new keys and no merge: {item!r}")
            pairs[item] = None
            position = _gap(text, position + 1)
            if text[position] not in ",}":
                pairs[item], position = _flow(text, position, depth)
                position = _gap(text, position)
        if text[position] == ",":
            position = _gap(text, position + 1)
        elif text[position] != closer:
            raise YamlError(f"expected `,` or `{closer}`: {text[position : position + 20]!r}")
    return (items if closer == "]" else pairs), position + 1


class _Reader:
    def __init__(self, text: str) -> None:
        self.lines = text.split("\n")
        self.index = 0
        self.depth = 0

    def peek(self) -> tuple[int, str] | None:
        """Indent and content of the next line that is not blank or a comment."""
        while self.index < len(self.lines):
            line = self.lines[self.index].rstrip()
            content = line.lstrip(" ")
            if content.startswith("\t"):
                raise YamlError(f"tab in the indentation of line {self.index + 1}")
            if content and not content.startswith("#"):
                return len(line) - len(content), content
            self.index += 1
        return None

    def block(self, indent: int) -> Value:
        head = self.peek()
        if self.depth >= MAX_DEPTH:
            raise YamlError("nested too deeply")
        self.depth += 1
        value = self.sequence(indent) if head and _is_dash(head[1]) else self.mapping(indent)
        self.depth -= 1
        return value

    def mapping(self, indent: int) -> dict[str, Value]:
        result: dict[str, Value] = {}
        while (line := self.peek()) and line[0] >= indent:
            match = _KEY.fullmatch(line[1])
            key = match["key"].strip("\"'") if match else ""
            if line[0] > indent or match is None or key in result or key == "<<":
                raise YamlError(f"cannot read line {self.index + 1}: {line[1]!r}")
            self.index += 1
            result[key] = self.value(match["rest"], indent, in_mapping=True)
        return result

    def sequence(self, indent: int) -> list[Value]:
        items: list[Value] = []
        while (line := self.peek()) and line[0] >= indent and (line[0] > indent or _is_dash(line[1])):
            if line[0] > indent:
                raise YamlError(f"cannot read line {self.index + 1}: {line[1]!r}")
            rest = line[1][1:].lstrip()
            if _is_dash(rest) or _KEY.fullmatch(rest):
                # `- key: value` opens a block at the column of `key`
                column = indent + len(line[1]) - len(rest)
                self.lines[self.index] = " " * column + rest
                items.append(self.block(column))
            else:
                self.index += 1
                items.append(self.value(rest, indent, in_mapping=False))
        return items

    def value(self, rest: str, parent: int, *, in_mapping: bool) -> Value:
        """What follows `key:` or `-`: on the same line, or in the lines below."""
        rest = rest.strip()
        if not rest or rest.startswith("#"):
            child = self.peek()
            if child and (child[0] > parent or (in_mapping and child[0] == parent and _is_dash(child[1]))):
                if _is_dash(child[1]) or _KEY.fullmatch(child[1]):
                    return self.block(child[0])
                self.index += 1  # a value written under its key
                return self.value(child[1], parent, in_mapping=in_mapping)
            return None
        if rest[0] in "|>":
            if not _BLOCK_HEADER.fullmatch(rest):
                raise YamlError(f"unsupported block scalar header {rest!r}")
            return self.block_scalar(parent)
        if rest[0] in "[{\"'":
            return self.flow(rest)
        if rest[0] in "&*!%@`" or rest.startswith("? "):
            raise YamlError(f"anchors, aliases, tags and complex keys are not supported: {rest!r}")
        content = _plain(rest)
        while (line := self.peek()) and line[0] > parent:
            content += " " + _plain(line[1])
            self.index += 1
        return _scalar(content)

    def block_scalar(self, parent: int) -> str:
        parts = []
        while self.index < len(self.lines):
            line = self.lines[self.index]
            if line.strip() and len(line) - len(line.lstrip(" ")) <= parent:
                break
            parts.append(line.strip())
            self.index += 1
        return " ".join(part for part in parts if part)

    def flow(self, text: str) -> Value:
        while True:
            try:
                value, end = _flow(text, 0)
                break
            except _IncompleteError:
                if self.index >= len(self.lines):
                    raise YamlError(f"never closed: {text[:40]!r}") from None
                text += "\n" + self.lines[self.index]
                self.index += 1
        tail = text[end:].strip()
        if tail and not tail.startswith("#"):
            raise YamlError(f"text after a value: {tail[:40]!r}")
        return value


def load_yaml(text: str) -> Value:
    """The single document of `text` (YamlError when anything in it is not understood)."""
    reader = _Reader(text.replace("\r\n", "\n"))
    head = reader.peek()
    if head and head[1] == "---":
        reader.index += 1
        head = reader.peek()
    if head is None:
        return None
    if head[1][0] in "[{":
        reader.index += 1
        value = reader.flow(head[1])
    else:
        value = reader.block(head[0])
    if reader.peek() is not None:
        raise YamlError(f"cannot read line {reader.index + 1}")
    return value
