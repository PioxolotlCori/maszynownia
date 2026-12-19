"""U8: a description change (existing behaviour, ADR 0013) changes no code and adds only proven requirements."""

from __future__ import annotations

import re

from maszynownia.common import Finding, GitError, Repo, RuleResult, Status, TraceConfig, matches
from maszynownia.trace.acceptance import active_changes, change_dir
from maszynownia.trace.origin import new_archives
from maszynownia.trace.specs import Requirement, parse_spec

_TYPE = re.compile(r"^\*\*Typ\*\*:[ \t]*stan zastany[ \t]*$", re.MULTILINE | re.IGNORECASE)
_STATUS = re.compile(r"^\*\*Status\*\*:[ \t]*zastane[ \t]*$", re.IGNORECASE)
_ORIGIN = re.compile(r"^\*\*Pochodzenie\*\*:[ \t]*(.*?)[ \t]*$")
_LABEL = re.compile(r"^\[([^\]]+)\][ \t]*")
# Labels that are evidence; the uncertain ones stay in proposal.md and never reach a delta or the main spec.
ORIGIN_LABELS = ("z testu", "z kodu", "z dokumentacji")
UNCERTAIN_LABELS = ("[do potwierdzenia]", "[podejrzenie b\u0142\u0119du]")
_LOCATION = re.compile(r"(::|:\d).*$")


def is_description(repo: Repo, change: str) -> bool:
    """The change describes existing behaviour: its proposal.md has the line `**Typ**: stan zastany`."""
    path = change_dir(change) + "proposal.md"
    return path in repo.files and _TYPE.search(repo.read(path)) is not None


def _origin_problems(repo: Repo, value: str) -> list[str]:
    """What is wrong with one `**Pochodzenie**:` value: `[label] path[::test|:lines]; ...`."""
    problems = []
    parts = [part.strip() for part in value.split(";") if part.strip()]
    if not parts:
        return ["empty `**Pochodzenie**:`"]
    for part in parts:
        label = _LABEL.match(part)
        if label is None or label.group(1) not in ORIGIN_LABELS:
            problems.append(f"origin {part[:40]!r} needs one of the labels [{'], ['.join(ORIGIN_LABELS)}]")
            continue
        path = _LOCATION.sub("", part[label.end() :].split()[0]) if part[label.end() :].strip() else ""
        if path not in repo.files:
            problems.append(f"origin path {path!r} does not exist")
    return problems


def _requirement_problems(repo: Repo, lines: list[str], req: Requirement) -> list[str]:
    """Status and origin lines of one requirement block (between its heading and its first scenario)."""
    end = req.scenarios[0].line - 1 if req.scenarios else len(lines)
    block = lines[req.line : end]
    problems = []
    if not any(_STATUS.match(line) for line in block):
        problems.append("no `**Status**: zastane`")
    origins = [match.group(1) for line in block if (match := _ORIGIN.match(line))]
    if len(origins) != 1:
        problems.append("needs exactly one `**Pochodzenie**:` line")
    else:
        problems.extend(_origin_problems(repo, origins[0]))
    return [f"requirement {req.rid or req.name!r}: {problem}" for problem in problems]


def description_problems(repo: Repo, change: str) -> list[Finding]:
    """U8 findings in the deltas of one description change (no code check: that needs the diff)."""
    findings: list[Finding] = []
    prefix = change_dir(change) + "specs/"
    for path in sorted(p for p in repo.files if p.startswith(prefix) and p.endswith("/spec.md")):
        text = repo.read(path)
        lines = text.splitlines()
        problems = [
            f"uncertain label {label} in a delta; keep it in proposal.md" for label in UNCERTAIN_LABELS if label in text
        ]
        for req in parse_spec(path, text, change).requirements:
            if req.section != "ADDED Requirements":
                problems.append(f"requirement {req.name!r} in `## {req.section}`: a description only adds")
            else:
                problems.extend(_requirement_problems(repo, lines, req))
        findings.extend(Finding("U8", path, problem) for problem in problems)
    return findings


def check_description(repo: Repo, config: TraceConfig, base: str | None) -> RuleResult:
    """U8: description changes (active or archived in this diff) touch no code, add only proven requirements."""
    title = "description changes touch no code and add only requirements with evidence"
    try:
        changes = [*active_changes(repo), *new_archives(repo, base)]
    except GitError as exc:
        message = f"cannot read base {base!r}: {exc}"
        return RuleResult("U8", title, [Finding("U8", "openspec/changes/", message, Status.UNMEASURED)])
    findings: list[Finding] = []
    for change in (change for change in changes if is_description(repo, change)):
        findings.extend(description_problems(repo, change))
        if base is None:
            message = "description change but no --base given, cannot tell whether this diff changes code"
            findings.append(Finding("U8", change_dir(change), message, Status.UNMEASURED))
            continue
        try:
            # test files are not code here even when `[trace] code` covers them (Rust unit tests in src/**)
            changed = repo.changed_since(base)
            code = sorted(path for path in changed if matches(path, config.code) and not matches(path, config.tests))
        except GitError as exc:
            findings.append(Finding("U8", change_dir(change), f"cannot read base {base!r}: {exc}", Status.UNMEASURED))
            continue
        if code:
            message = f"code changed ({code[0]}{', ...' if len(code) > 1 else ''}) in a description change"
            findings.append(Finding("U8", change_dir(change), message))
    return RuleResult("U8", title, findings)
