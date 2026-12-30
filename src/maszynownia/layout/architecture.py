"""L7: the architecture file has a components diagram and a flow diagram, and every connection is on the former."""

from __future__ import annotations

import re

from maszynownia.common import ArchitectureConfig, Finding, Repo, RuleResult, Status
from maszynownia.layout.markdown import Block, MarkdownError, mermaid_blocks
from maszynownia.layout.mermaid import FLOWCHART_TYPES, Flowchart, MermaidError, diagram_type, parse_flowchart
from maszynownia.layout.yaml_subset import YamlError, load_yaml

MAX_NODES = 15


class _UnreadableError(Exception):
    """A file or block that L7 cannot measure."""


def _read(repo: Repo, path: str) -> str:
    try:
        return (repo.root / path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise _UnreadableError(str(exc)) from exc


def _end_name(value: object) -> str:
    """`stack/component` -> `component`, `ext:x` and `host:x` -> `x`."""
    if isinstance(value, str):
        kind, separator, rest = value.partition(":")
        name = rest if separator and kind in ("ext", "host") else value.rsplit("/", 1)[-1]
        if name:
            return name
    raise _UnreadableError(f"a connection end must be a name, not {value!r}")


def connection_names(text: str) -> list[str]:
    """The names of both ends of every entry of the `connections` list, each once, in file order."""
    try:
        data = load_yaml(text)
    except YamlError as exc:
        raise _UnreadableError(str(exc)) from exc
    items = data.get("connections") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise _UnreadableError("no top-level `connections` list (write `connections: []` when there is none)")
    names: dict[str, None] = {}
    for item in items:
        if not isinstance(item, dict):
            raise _UnreadableError(f"a connection must be a mapping, not {item!r}")
        for side in ("to", "from"):
            if item.get(side) is not None:
                names[_end_name(item[side])] = None
    return list(names)


def _shown(name: str, chart: Flowchart) -> bool:
    """A whole word, in any case; `-` is part of a word, so `postgres` is not found in `my-postgres`."""
    word = re.compile(rf"(?<![\w-]){re.escape(name.casefold())}(?![\w-])")
    return any(word.search(text.casefold()) for text in chart.names)


class _Check:
    def __init__(self, repo: Repo, config: ArchitectureConfig) -> None:
        self.repo = repo
        self.config = config
        self.findings: list[Finding] = []
        self.notes: list[str] = []

    def missing(self, key: str, message: str) -> None:
        self.findings.append(Finding("L7", self.config.doc, message, key=key))

    def unmeasured(self, path: str, reason: object) -> None:
        self.findings.append(Finding("L7", path, f"cannot read it: {reason}", Status.UNMEASURED))

    def blocks(self) -> list[Block] | None:
        """The diagrams of the architecture file; None when it cannot be read."""
        doc = self.config.doc
        if doc not in self.repo.files:
            self.missing("file", "the architecture file is missing")
            return []
        try:
            return mermaid_blocks(_read(self.repo, doc))
        except (MarkdownError, _UnreadableError) as exc:
            self.unmeasured(doc, exc)
            return None

    def components(self, blocks: list[Block]) -> None:
        heading = self.config.components_heading
        charts, unreadable = [], False
        for block in (b for b in blocks if b.under(heading)):
            try:
                if diagram_type(block.body) in FLOWCHART_TYPES:
                    charts.append(parse_flowchart(block.body))
            except MermaidError as exc:
                self.unmeasured(self.config.doc, f"a diagram of section `{heading}`: {exc}")
                unreadable = True
        for chart in charts:
            if chart.node_count > MAX_NODES:
                self.notes.append(
                    f"L7 {self.config.doc}: a diagram of section `{heading}` has {chart.node_count} nodes "
                    f"(more than {MAX_NODES}); consider splitting it"
                )
        if unreadable:
            return  # a name may be on the diagram that was not read
        if not charts:
            self.missing("components", f"section `{heading}` has no mermaid flowchart")
        self.connections(charts)

    def connections(self, charts: list[Flowchart]) -> None:
        path = self.config.connections
        if path not in self.repo.files:
            return
        try:
            names = connection_names(_read(self.repo, path))
        except _UnreadableError as exc:
            self.unmeasured(path, exc)
            return
        for name in names:
            if not any(_shown(name, chart) for chart in charts):
                self.missing(
                    f"connection:{name}",
                    f"`{name}` (a connection end in {path}) is on no node or frame of the diagrams "
                    f"of section `{self.config.components_heading}`",
                )

    def flow(self, blocks: list[Block]) -> None:
        heading = self.config.flow_heading
        kinds = []
        for block in (b for b in blocks if b.under(heading)):
            try:
                kinds.append(diagram_type(block.body))
            except MermaidError as exc:
                self.unmeasured(self.config.doc, f"a diagram of section `{heading}`: {exc}")
                return
        if not any(kind in (*FLOWCHART_TYPES, "sequenceDiagram") for kind in kinds):
            self.missing("flow", f"section `{heading}` has no mermaid flowchart or sequenceDiagram")


def check_architecture(repo: Repo, config: ArchitectureConfig) -> list[RuleResult]:
    """L7, only in a repo that turns it on ([architecture] enabled); otherwise no result at all."""
    if not config.enabled:
        return []
    check = _Check(repo, config)
    blocks = check.blocks()
    if blocks is not None:
        check.components(blocks)
        check.flow(blocks)
    return [
        RuleResult("L7", "the architecture file shows components, flow and connections", check.findings, check.notes)
    ]
