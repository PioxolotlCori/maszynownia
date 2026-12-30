"""L7: the architecture file has a components diagram and a flow diagram, and every connection is on the former."""

from __future__ import annotations

import re
from collections import Counter

from maszynownia.common import (
    CONFIG_PATH,
    ArchitectureConfig,
    ConfigError,
    Finding,
    GitError,
    Repo,
    RuleResult,
    Status,
    git,
    parse_architecture,
)
from maszynownia.layout.markdown import Block, MarkdownError, mermaid_blocks
from maszynownia.layout.mermaid import (
    FLOWCHART_TYPES,
    Flowchart,
    MermaidError,
    diagram_type,
    parse_flowchart,
    sequence_has_content,
)
from maszynownia.layout.yaml_subset import YamlError, load_yaml

MAX_NODES = 15
TITLE = "the architecture file shows components, flow and connections"
_SETTINGS = ("doc", "connections", "components_heading", "flow_heading")


class _UnreadableError(Exception):
    """A file or block that L7 cannot measure."""


def _read(repo: Repo, path: str) -> str:
    try:
        return (repo.root / path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise _UnreadableError(str(exc)) from exc


def _split(end: str) -> tuple[str | None, str]:
    """`stack/component` -> (stack, component); `ext:x` and `host:x` -> (None, x)."""
    kind, separator, rest = end.partition(":")
    if separator and kind in ("ext", "host"):
        return None, rest
    stack, _, name = end.rpartition("/")
    return stack or None, name


def _end(value: object) -> str:
    if isinstance(value, str) and _split(value)[1]:
        return value
    raise _UnreadableError(f"a connection end must be a name, not {value!r}")


def connection_ends(text: str) -> list[str]:
    """Both ends of every entry of the `connections` list as written, each once; `to` is required."""
    try:
        data = load_yaml(text)
    except YamlError as exc:
        raise _UnreadableError(str(exc)) from exc
    items = data.get("connections") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise _UnreadableError("no top-level `connections` list (write `connections: []` when there is none)")
    ends: dict[str, None] = {}
    for item in items:
        if not isinstance(item, dict):
            raise _UnreadableError(f"a connection must be a mapping, not {item!r}")
        ends[_end(item.get("to"))] = None
        if item.get("from") is not None:
            ends[_end(item["from"])] = None
    return list(ends)


def _word(name: str, text: str) -> bool:
    """A whole word, in any case; `-` and an inner `.` are parts of a word (a full stop is not)."""
    pattern = rf"(?<![\w-])(?<![\w-]\.){re.escape(name.casefold())}(?![\w-])(?!\.[\w-])"
    return re.search(pattern, text.casefold()) is not None


def _shown(stack: str | None, name: str, charts: list[Flowchart]) -> bool:
    """A node or frame shows `name`; with `stack`, it or a frame around it shows that too."""
    return any(
        _word(name, text) and (stack is None or any(_word(stack, title) for title in (text, *around)))
        for chart in charts
        for text, around in chart.shown
    )


class _Check:
    def __init__(self, repo: Repo, config: ArchitectureConfig, before: ArchitectureConfig, fork: str | None) -> None:
        self.repo = repo
        self.config = config
        self.before = before  # the settings where this branch forked from the base
        self.fork = fork
        self.findings: list[Finding] = []
        self.notes: list[str] = []

    def missing(self, key: str, message: str, path: str | None = None) -> None:
        self.findings.append(Finding("L7", path or self.config.doc, message, key=key))

    def unmeasured(self, path: str, reason: object) -> None:
        self.findings.append(Finding("L7", path, f"cannot read it: {reason}", Status.UNMEASURED))

    def changed_settings(self) -> None:
        if not self.before.enabled:
            return
        for key in _SETTINGS:
            old, new = getattr(self.before, key), getattr(self.config, key)
            if old != new:
                self.notes.append(f"L7 {CONFIG_PATH}: [architecture] {key} changed from {old!r} to {new!r}")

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

    def ends(self) -> list[str]:
        """The connection ends to look for; a missing file never switches the check off silently."""
        path = self.config.connections
        if path in self.repo.files:
            try:
                return connection_ends(_read(self.repo, path))
            except _UnreadableError as exc:
                self.unmeasured(path, exc)
        elif self.config.connections_explicit:
            self.unmeasured(path, "[architecture] connections names it, but there is no such file")
        elif self.was_there(path) or (self.before.enabled and self.was_there(self.before.connections)):
            # no key: nothing for the baseline to hide
            self.missing("", "the connections file of the base is gone; connections are no longer checked", path)
        else:
            self.notes.append(f"L7 {path}: no such file, connections are not checked")
        return []

    def was_there(self, path: str) -> bool:
        return self.fork is not None and self.repo.read_at(self.fork, path) is not None

    def chart(self, block: Block, heading: str) -> Flowchart | None:
        """The parsed flowchart of `block`, None for another diagram type (MermaidError is UNMEASURED)."""
        try:
            return parse_flowchart(block.body) if diagram_type(block.body) in FLOWCHART_TYPES else None
        except MermaidError as exc:
            self.unmeasured(self.config.doc, f"a diagram of section `{heading}`: {exc}")
            raise

    def components(self, blocks: list[Block]) -> list[Flowchart] | None:
        """The components diagrams that show something; None when one of them cannot be read."""
        heading = self.config.components_heading
        charts, unreadable = [], False
        for block in (b for b in blocks if b.under(heading)):
            try:
                chart = self.chart(block, heading)
            except MermaidError:
                unreadable = True
                continue
            if chart and chart.node_count:
                charts.append(chart)
        for chart in charts:
            if chart.node_count > MAX_NODES:
                self.notes.append(
                    f"L7 {self.config.doc}: a diagram of section `{heading}` has {chart.node_count} nodes "
                    f"(more than {MAX_NODES}); consider splitting it"
                )
        if unreadable:
            return None
        if not charts:
            self.missing("components", f"section `{heading}` has no mermaid flowchart with a node")
        return charts

    def connections(self, ends: list[str], charts: list[Flowchart]) -> None:
        names = Counter(_split(end)[1].casefold() for end in ends)
        for end in ends:
            stack, name = _split(end)
            repeated = names[name.casefold()] > 1
            if _shown(stack if repeated else None, name, charts):
                continue
            message = (
                f"`{end}` (a connection end in {self.config.connections}) is on no node or frame of the diagrams "
                f"of section `{self.config.components_heading}`"
            )
            if repeated and stack:
                message += f"; `{name}` is in more than one stack, so its node or frame must name `{stack}` too"
            self.missing(f"connection:{end}", message)

    def flow(self, blocks: list[Block]) -> None:
        heading = self.config.flow_heading
        shown, unreadable = False, False
        for block in (b for b in blocks if b.under(heading)):
            try:
                chart = self.chart(block, heading)
            except MermaidError:
                unreadable = True
                continue
            if chart:
                shown = shown or chart.node_count > 0
            elif diagram_type(block.body) == "sequenceDiagram":
                shown = shown or sequence_has_content(block.body)
        if not shown and not unreadable:
            self.missing("flow", f"section `{heading}` has no mermaid flowchart or sequenceDiagram with content")

    def run(self) -> RuleResult:
        self.changed_settings()
        blocks = self.blocks()
        ends = self.ends()
        if blocks is not None:
            charts = self.components(blocks)
            if charts is not None:
                self.connections(ends, charts)
            self.flow(blocks)
        return RuleResult("L7", TITLE, self.findings, self.notes)


def _at_base(repo: Repo, base: str | None) -> tuple[str | None, ArchitectureConfig]:
    """The fork point from `base` and the settings there (defaults without a base or a config)."""
    if base is None:
        return None, ArchitectureConfig()
    fork = git(repo.root, "merge-base", base, "HEAD").strip()
    text = repo.read_at(fork, CONFIG_PATH)
    return fork, ArchitectureConfig() if text is None else parse_architecture(text)


def _result(finding: Finding) -> list[RuleResult]:
    return [RuleResult("L7", TITLE, [finding])]


def check_architecture(repo: Repo, config: ArchitectureConfig, base: str | None = None) -> list[RuleResult]:
    """L7: a result only where the repo turns it on, or where this diff turns it off."""
    try:
        fork, before = _at_base(repo, base)
    except (GitError, ConfigError) as exc:
        if not config.enabled and isinstance(exc, GitError):
            return []  # an unreadable --base already fails U9
        message = f"cannot compare with the base {base!r}: {exc}"
        return _result(Finding("L7", CONFIG_PATH, message, Status.UNMEASURED))
    if config.enabled:
        return [_Check(repo, config, before, fork).run()]
    if before.enabled:
        return _result(Finding("L7", CONFIG_PATH, "[architecture] was on in the base and is turned off"))
    return []
