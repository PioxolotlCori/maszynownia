"""OpenSpec specs and deltas read as requirements with `**ID**:` lines and numbered scenarios (ADR 0004, 0005)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from maszynownia.common import Repo

SPECS_DIR = "openspec/specs/"
CHANGES_DIR = "openspec/changes/"
ARCHIVE_DIR = CHANGES_DIR + "archive/"

REQUIREMENT_ID = re.compile(r"^[A-Z][A-Z0-9]*-\d{3,}$")
SCENARIO_ID = re.compile(r"^([A-Z][A-Z0-9]*-\d{3,})\.(\d+)$")

_SECTION = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_REQUIREMENT = re.compile(r"^###[ \t]+Requirement:[ \t]*(.+?)[ \t]*$")
_SCENARIO = re.compile(r"^####[ \t]+Scenario:[ \t]*(.+?)[ \t]*$")
_HEADING = re.compile(r"^#{1,4}[ \t]")
_ID_LINE = re.compile(r"^\*\*ID\*\*:[ \t]*(.*?)[ \t]*$")
_FENCE = re.compile(r"^[ \t]*(```|~~~)")

DELTA_SECTIONS = ("ADDED Requirements", "MODIFIED Requirements", "REMOVED Requirements", "RENAMED Requirements")
# Sections whose requirement blocks carry full content (and so need IDs).
CONTENT_SECTIONS = ("Requirements", "ADDED Requirements", "MODIFIED Requirements")


@dataclass
class Scenario:
    title: str
    line: int

    @property
    def sid(self) -> str | None:
        """The scenario ID at the start of the title (`ABC-001.1 Name`), None when it has none."""
        first = self.title.split(maxsplit=1)[0] if self.title else ""
        return first if SCENARIO_ID.match(first) else None

    @property
    def name(self) -> str:
        return self.title.split(maxsplit=1)[1] if self.sid and " " in self.title else self.title


@dataclass
class Requirement:
    name: str
    line: int
    section: str
    id_values: list[tuple[int, str]] = field(default_factory=list)
    scenarios: list[Scenario] = field(default_factory=list)

    @property
    def rid(self) -> str | None:
        """The requirement ID when there is exactly one well-formed `**ID**:` line."""
        if len(self.id_values) == 1 and REQUIREMENT_ID.match(self.id_values[0][1]):
            return self.id_values[0][1]
        return None


@dataclass
class SpecDoc:
    path: str
    change: str | None  # change ID for a delta, None for a main spec
    requirements: list[Requirement] = field(default_factory=list)

    @property
    def capability(self) -> str:
        rest = self.path.removeprefix(SPECS_DIR) if self.change is None else self.path.split("/specs/", 1)[1]
        return rest.removesuffix("/spec.md")

    def with_content(self) -> list[Requirement]:
        """Requirements whose block is full content: all in a main spec, ADDED and MODIFIED in a delta."""
        return [req for req in self.requirements if req.section in CONTENT_SECTIONS]


def parse_spec(path: str, text: str, change: str | None) -> SpecDoc:
    """Split a spec into requirement blocks; fenced code is skipped."""
    doc = SpecDoc(path, change)
    section = ""
    current: Requirement | None = None
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE.match(line):
            in_fence = not in_fence
        if in_fence:
            continue
        if (match := _SECTION.match(line)) is not None:
            section, current = match.group(1), None
        elif (match := _REQUIREMENT.match(line)) is not None:
            current = Requirement(match.group(1), number, section)
            doc.requirements.append(current)
        elif current is None:
            continue
        elif (match := _SCENARIO.match(line)) is not None:
            current.scenarios.append(Scenario(match.group(1), number))
        elif (match := _ID_LINE.match(line)) is not None and not current.scenarios:
            current.id_values.append((number, match.group(1)))
        elif _HEADING.match(line):
            current = None
    return doc


def change_of(path: str) -> str | None:
    """The active change ID of a path under openspec/changes/<id>/, None for archive and other paths."""
    if not path.startswith(CHANGES_DIR) or path.startswith(ARCHIVE_DIR):
        return None
    rest = path.removeprefix(CHANGES_DIR)
    return rest.split("/", 1)[0] if "/" in rest else None


def _is_delta(path: str) -> bool:
    change = change_of(path)
    return change is not None and path.startswith(f"{CHANGES_DIR}{change}/specs/") and path.endswith("/spec.md")


def load_specs(repo: Repo) -> list[SpecDoc]:
    """Main specs (openspec/specs/**/spec.md) and deltas of active changes, in path order."""
    docs = []
    for path in repo.files:
        if path.startswith(SPECS_DIR) and path.endswith("/spec.md"):
            docs.append(parse_spec(path, repo.read(path), None))
        elif _is_delta(path):
            docs.append(parse_spec(path, repo.read(path), change_of(path)))
    return docs


def known_scenarios(docs: list[SpecDoc]) -> dict[str, str]:
    """Scenario ID -> spec path, from main specs and ADDED/MODIFIED blocks of deltas."""
    known: dict[str, str] = {}
    for doc in docs:
        for req in doc.with_content():
            for scenario in req.scenarios:
                if scenario.sid is not None:
                    known.setdefault(scenario.sid, doc.path)
    return known
