"""L6: ADRs in docs/adr/ are numbered MADR files with a valid status."""

from __future__ import annotations

import re

from maszynownia.common import Finding, Repo, RuleResult

ADR_DIR = "docs/adr/"
_NAME = re.compile(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
_STATUSES = {"proposed", "rejected", "accepted", "deprecated"}
# `amended by`: a later ADR replaces only some parts; the rest of the decision still holds.
_REPLACED = re.compile(r"^(superseded|amended) by (ADR-)?\d{4}\b", re.IGNORECASE)


def _frontmatter_status(text: str) -> str | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            return None
        key, sep, value = line.partition(":")
        if sep and key.strip() == "status":
            return value.strip().strip("\"'")
    return None


def _status_problem(text: str) -> str | None:
    status = _frontmatter_status(text)
    if status is None:
        return "no `status:` in the MADR frontmatter"
    if status in _STATUSES or _REPLACED.match(status):
        return None
    allowed = "proposed|rejected|accepted|deprecated|superseded by ADR-NNNN|amended by ADR-NNNN"
    return f"status {status!r} is not a MADR status ({allowed})"


def check_adrs(repo: Repo) -> RuleResult:
    """L6: `NNNN-slug.md` names, unique numbers, MADR status in the frontmatter."""
    findings = []
    numbers: dict[str, str] = {}
    for path in repo.files:
        name = path.removeprefix(ADR_DIR)
        if not path.startswith(ADR_DIR) or "/" in name or name == "README.md" or not name.endswith(".md"):
            continue
        match = _NAME.match(name)
        if match is None:
            findings.append(Finding("L6", path, "ADR file name must be NNNN-lowercase-slug.md"))
            continue
        number = match.group(1)
        if number in numbers:
            findings.append(Finding("L6", path, f"ADR number {number} already used by {numbers[number]}"))
        numbers.setdefault(number, path)
        problem = _status_problem(repo.read(path))
        if problem is not None:
            findings.append(Finding("L6", path, problem))
    return RuleResult("L6", "ADRs are numbered MADR files", findings)
