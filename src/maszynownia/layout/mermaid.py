"""A slice of Mermaid: the type of a diagram, and the nodes and frames of a flowchart.

Only names a reader sees on a node or a frame are collected: never the text on a link, a comment or a style line.
Syntax that is not understood raises MermaidError, so a diagram is never half read.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

FLOWCHART_TYPES = ("flowchart", "flowchart-elk", "graph")
_OTHER_TYPES = re.compile(
    r"sequenceDiagram|classDiagram(?:-v2)?|stateDiagram(?:-v2)?|erDiagram|journey|gantt|pie|mindmap|timeline|gitGraph"
    r"|quadrantChart|requirementDiagram|C4(?:Context|Container|Component|Dynamic|Deployment)|kanban"
    r"|(?:sankey|xychart|block|packet|architecture)(?:-beta)?"
)

_PREAMBLE = re.compile(r"\s*(?:---[ \t]*\n.*?\n[ \t]*---[ \t]*(?=\n|$)|%%\{.*?\}%%|%%[^\n]*)", re.DOTALL)
_GAP = re.compile(r"(?:[\s;]+|%%\{.*?\}%%|%%[^\n]*)*", re.DOTALL)
_SPACES = re.compile(r"[ \t\r]*")
_END_OF_STATEMENT = re.compile(r"[ \t\r]*(?=\n|;|%%|$)")
# The rest of a statement: up to a newline or `;` that is not inside quotes.
_REST = re.compile(r'(?:"[^"]*"|[^"\n;])*')
_KEYWORD = re.compile(r"(subgraph|end|direction|style|classDef|class|click|linkStyle)(?=[ \t\r\n;]|$)")
_ACCESSIBILITY = re.compile(r"accDescr[ \t]*\{[^}]*\}|acc(?:Title|Descr)[ \t]*:[^\n]*")
_ID = re.compile(r"\w+(?:[-.]\w+)*")
_EDGE_ID = re.compile(r"\w[\w-]*@(?=[<xo]?[-=~])")
_CLASS = re.compile(r":::[\w-]+")
_LINK = re.compile(r"[<xo]?(?:-{2,}[>xo]|-{3,}|={2,}[>xo]|={3,}|-\.+-[>xo]?|~{3,})")
_TEXT_LINK = re.compile(
    r'[<xo]?(?:--|==|-\.)(?!>)[ \t]*(?:"[^"]*"|[^\n"|]+?)[ \t]*(?:-{2,}[>xo]|-{3,}|={2,}[>xo]|={3,}|\.+-[>xo]?)'
)
_PIPE_LABEL = re.compile(r'[ \t]*\|(?:"[^"]*"|[^|"\n])*\|')
_SHAPE_DATA = re.compile(r'@\{((?:"[^"]*"|[^{}"])*)\}')
_DATA_LABEL = re.compile(r'\blabel[ \t]*:[ \t]*(?:"([^"]*)"|([^,\n]+))')
_SUBGRAPH_WITH_TITLE = re.compile(r'([^\s\["]+)[ \t]*\[(.*)\]')
# Longest opener first; a label ends at the first of its closers.
_SHAPES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("(((", (")))",)),
    ("((", ("))",)),
    ("([", ("])",)),
    ("[[", ("]]",)),
    ("[(", (")]",)),
    ("[/", ("/]", "\\]")),
    ("[\\", ("\\]", "/]")),
    ("{{", ("}}",)),
    ("[", ("]",)),
    ("(", (")",)),
    ("{", ("}",)),
    (">", ("]",)),
)


class MermaidError(Exception):
    """A block whose type or syntax is not recognised."""


@dataclass
class Flowchart:
    """What a flowchart shows: its node IDs, its frame IDs and every name written on either."""

    ids: set[str] = field(default_factory=set)
    frames: set[str] = field(default_factory=set)
    names: list[str] = field(default_factory=list)

    @property
    def node_count(self) -> int:
        return len(self.ids - self.frames)


def _start(body: str) -> int:
    """Where the diagram itself begins: after front matter, directives and comments."""
    position = 0
    while match := _PREAMBLE.match(body, position):
        position = match.end()
    return position


def diagram_type(body: str) -> str:
    """The first word of the diagram (MermaidError when Mermaid has no such diagram)."""
    words = body[_start(body) :].replace(";", " ").split()
    word = words[0] if words else ""
    if word not in FLOWCHART_TYPES and not _OTHER_TYPES.fullmatch(word):
        raise MermaidError(f"unknown diagram type {word!r}")
    return word


def _visible(label: str) -> str:
    """A label as a reader sees it: no line-break tags, markup or markdown emphasis."""
    text = re.sub(r"<[^>]*>|\\n", " ", label)
    return html.unescape(text.replace("*", "").replace("`", ""))


class _Parser:
    def __init__(self, body: str) -> None:
        self.text = body
        self.position = _start(body)
        self.chart = Flowchart()

    def take(self, pattern: re.Pattern[str]) -> re.Match[str] | None:
        match = pattern.match(self.text, self.position)
        if match:
            self.position = match.end()
        return match

    def error(self) -> MermaidError:
        line = self.text.count("\n", 0, self.position) + 1
        content = self.text.split("\n")[line - 1].strip()
        return MermaidError(f"cannot read line {line} of the flowchart: {content!r}")

    def parse(self) -> Flowchart:
        self.take(_GAP)
        self.take(_REST)  # the header: `flowchart LR`
        while True:
            self.take(_GAP)
            if self.position >= len(self.text):
                return self.chart
            self.statement()

    def statement(self) -> None:
        if self.take(_ACCESSIBILITY):
            return
        keyword = self.take(_KEYWORD)
        if keyword is None:
            self.chain()
            return
        rest = self.take(_REST)
        if keyword[1] == "subgraph" and rest:
            self.frame(rest[0].strip())

    def frame(self, rest: str) -> None:
        titled = _SUBGRAPH_WITH_TITLE.fullmatch(rest)
        names = [titled[1], titled[2]] if titled else [rest]
        self.chart.frames.add(names[0].strip('"'))
        self.chart.names.extend(_visible(name.strip('"')) for name in names if name)

    def chain(self) -> None:
        """`A[x] & B -->|text| C`: groups of nodes joined by links."""
        self.group()
        while not self.take(_END_OF_STATEMENT):
            self.take(_SPACES)
            self.take(_EDGE_ID)
            if not (self.take(_LINK) or self.take(_TEXT_LINK)):
                raise self.error()
            self.take(_PIPE_LABEL)
            self.take(_SPACES)
            self.group()

    def group(self) -> None:
        self.node()
        while self.take(re.compile(r"[ \t]*&[ \t]*")):
            self.node()

    def node(self) -> None:
        match = self.take(_ID)
        if match is None:
            raise self.error()
        self.chart.ids.add(match[0])
        self.chart.names.append(match[0])
        data = self.take(_SHAPE_DATA)
        if data:
            label = _DATA_LABEL.search(data[1])
            if label:
                self.chart.names.append(_visible(label[1] or label[2]))
        else:
            self.shape()
        self.take(_CLASS)

    def shape(self) -> None:
        for opener, closers in _SHAPES:
            if self.text.startswith(opener, self.position):
                self.position += len(opener)
                self.chart.names.append(_visible(self.label(closers)))
                return

    def label(self, closers: tuple[str, ...]) -> str:
        self.take(_SPACES)
        if self.text.startswith('"', self.position):
            end = self.text.find('"', self.position + 1)
            label = self.text[self.position + 1 : end]
            self.position = end + 1
            self.take(_SPACES)
        else:
            found = [end for closer in closers if (end := self.text.find(closer, self.position)) >= 0]
            end = min(found, default=-1)
            label = self.text[self.position : end]
            self.position = max(end, self.position)
            if any(sign in label for sign in '[](){}"'):
                raise self.error()  # Mermaid rejects these in an unquoted label
        closer = next((c for c in closers if self.text.startswith(c, self.position)), None)
        if end < 0 or closer is None:
            raise self.error()
        self.position += len(closer)
        return label


def parse_flowchart(body: str) -> Flowchart:
    """Nodes and frames of a `flowchart` / `graph` block (MermaidError on syntax that is not understood)."""
    return _Parser(body).parse()
