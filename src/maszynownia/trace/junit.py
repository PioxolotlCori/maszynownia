"""JUnit XML reports (pytest `--junitxml`, vitest and others): which test cases ran and how they ended."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from pathlib import Path
from xml.parsers import expat


class Outcome(enum.StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class Case:
    classname: str
    name: str
    file: str
    outcome: Outcome
    status: str = ""  # GUT only (`pass`, `fail`, `pending`, `no asserts`)

    @property
    def base_name(self) -> str:
        """The name without pytest parametrisation (`test_x[a-b]` -> `test_x`)."""
        return self.name.split("[", 1)[0]


class JunitError(Exception):
    """The report is missing or is not readable XML."""


class _Reader:
    def __init__(self) -> None:
        self.cases: list[Case] = []
        self._open: dict[str, str] | None = None
        self._outcome = Outcome.PASSED

    def start(self, tag: str, attrs: dict[str, str]) -> None:
        if tag == "testcase":
            self._open, self._outcome = attrs, Outcome.PASSED
        elif self._open is not None and tag in ("failure", "error"):
            self._outcome = Outcome.FAILED
        elif self._open is not None and tag == "skipped" and self._outcome is Outcome.PASSED:
            self._outcome = Outcome.SKIPPED

    def end(self, tag: str) -> None:
        if tag == "testcase" and self._open is not None:
            attrs = self._open
            names = (attrs.get("classname", ""), attrs.get("name", ""), attrs.get("file", ""))
            self.cases.append(Case(*names, self._outcome, attrs.get("status", "")))
            self._open = None


def read_junit(path: Path) -> list[Case]:
    """All test cases of one report (raises JunitError when it cannot be read)."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise JunitError(f"cannot read {path}: {exc}") from exc
    reader = _Reader()
    parser = expat.ParserCreate()
    # No DTDs or entities in JUnit: refuse them instead of expanding (entity expansion attacks).
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.EntityDeclHandler = _refuse_entities
    parser.StartElementHandler = reader.start
    parser.EndElementHandler = reader.end
    try:
        parser.Parse(data, True)
    except (expat.ExpatError, JunitError) as exc:
        raise JunitError(f"{path} is not valid JUnit XML: {exc}") from exc
    return reader.cases


def _refuse_entities(*_: object) -> None:
    raise JunitError("entity declarations are not allowed")
