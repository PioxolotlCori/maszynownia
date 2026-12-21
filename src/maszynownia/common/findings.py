"""Result model shared by all rules: a finding is either an error or an unmeasured rule."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field


class Status(enum.StrEnum):
    """Outcome of one finding. UNMEASURED fails exactly like ERROR: not measured never means passed."""

    ERROR = "ERROR"
    UNMEASURED = "UNMEASURED"


@dataclass(frozen=True)
class Finding:
    """One violation (or one missing measurement) reported by a rule."""

    code: str
    path: str
    message: str
    status: Status = Status.ERROR
    key: str = ""  # stable identity inside `path` (e.g. a scenario ID), used by the baseline

    def line(self) -> str:
        """Render as `CODE path: message` (UNMEASURED is spelled out so it cannot be mistaken for a pass)."""
        prefix = "UNMEASURED " if self.status is Status.UNMEASURED else ""
        return f"{self.code} {self.path}: {prefix}{self.message}"


@dataclass(frozen=True)
class RuleResult:
    """All findings of one rule; a rule with no findings passed."""

    code: str
    title: str
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # information for the reviewer; never a failure

    @property
    def passed(self) -> bool:
        return not self.findings
