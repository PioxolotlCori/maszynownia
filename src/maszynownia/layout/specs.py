"""L5: openspec/specs/ holds only the current behaviour contract, never deltas, side files or placeholders."""

from __future__ import annotations

import re

from maszynownia.common import Finding, Repo, RuleResult

SPECS_DIR = "openspec/specs/"
SPEC_FILE = "spec.md"
_DELTA = re.compile(r"^##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\b", re.MULTILINE)
# `openspec archive` of a new capability writes this placeholder as its Purpose; the closing step replaces it.
_PLACEHOLDER = "TBD - created by archiving"
# Origin labels of a description (ADR 0013) that mean "not decided": they never belong in the contract.
_UNCERTAIN = ("[do potwierdzenia]", "[podejrzenie b\u0142\u0119du]")


def _file_problem(rest: str) -> str | None:
    # OpenSpec reads only files named spec.md, at any depth (nested capabilities); anything else is invisible to it.
    if "/" not in rest:
        return "expected openspec/specs/<capability>/spec.md"
    if rest.rpartition("/")[2] != SPEC_FILE:
        return "only spec.md may live in a capability directory (OpenSpec ignores other files)"
    return None


def check_specs(repo: Repo) -> RuleResult:
    """L5: each capability directory has only spec.md; no spec carries delta sections or the archive placeholder."""
    findings = []
    for path in repo.files:
        if not path.startswith(SPECS_DIR):
            continue
        problem = _file_problem(path.removeprefix(SPECS_DIR))
        if problem is not None:
            findings.append(Finding("L5", path, problem))
            continue
        text = repo.read(path)
        delta = _DELTA.search(text)
        if delta is not None:
            message = f"delta section `{delta.group(0)}` in a main spec; deltas live in openspec/changes/<id>/specs/"
            findings.append(Finding("L5", path, message))
        if _PLACEHOLDER in text:
            message = f"placeholder Purpose `{_PLACEHOLDER} ...` left by the archive; write the goal from proposal.md"
            findings.append(Finding("L5", path, message))
        for label in (label for label in _UNCERTAIN if label in text):
            message = f"uncertain label {label} in the main spec; open questions stay in the change's proposal.md"
            findings.append(Finding("L5", path, message))
    return RuleResult("L5", "openspec/specs/ has only spec.md without deltas, placeholders or open questions", findings)
