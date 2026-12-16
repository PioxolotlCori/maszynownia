"""U1: every requirement has one stable `**ID**:` and every scenario a `<ID>.<n>` number (ADR 0004, 0005)."""

from __future__ import annotations

from dataclasses import dataclass, field

from maszynownia.common import Finding, RuleResult
from maszynownia.trace.specs import REQUIREMENT_ID, Requirement, SpecDoc

MODIFIED = "MODIFIED Requirements"


@dataclass
class _Owners:
    """Who already uses an ID: requirement ID -> (path, capability, name); scenario ID -> path."""

    requirements: dict[str, tuple[str, str, str]] = field(default_factory=dict)
    scenarios: dict[str, str] = field(default_factory=dict)


def _id_problem(req: Requirement) -> str | None:
    if len(req.id_values) > 1:
        return f"requirement {req.name!r} has {len(req.id_values)} `**ID**:` lines, expected one"
    if req.id_values and not REQUIREMENT_ID.match(req.id_values[0][1]):
        return f"requirement {req.name!r}: ID {req.id_values[0][1]!r} is not PREFIX-NNN (e.g. ABC-123)"
    if req.id_values:
        return None
    if req.section == MODIFIED:
        # OpenSpec replaces the whole block on archive: without the line the ID silently disappears (ADR 0004).
        return f"MODIFIED requirement {req.name!r} must repeat its `**ID**:` line, archive would drop it"
    return f"requirement {req.name!r} has no ID; add `**ID**: ABC-123` under the requirement heading"


def _clash(doc: SpecDoc, req: Requirement, owners: _Owners) -> str | None:
    rid = req.rid or ""
    if req.section == MODIFIED:
        for owned, (path, capability, name) in owners.requirements.items():
            if capability == doc.capability and name == req.name and owned != rid:
                return f"requirement {req.name!r} has ID {owned} in {path}; MODIFIED must keep it, not {rid}"
    owner = owners.requirements.get(rid)
    if owner is None:
        return None
    path, capability, name = owner
    if req.section == MODIFIED and capability == doc.capability and name == req.name:
        return None  # a MODIFIED block repeats the ID of the main requirement it replaces
    return f"requirement {req.name!r}: ID {rid} already used by {name!r} in {path}"


def _scenario_findings(doc: SpecDoc, req: Requirement, seen: dict[str, str]) -> list[Finding]:
    findings = []
    for scenario in req.scenarios:
        sid = scenario.sid
        where = f"line {scenario.line}: scenario {scenario.title!r}"
        if sid is None:
            hint = f"{req.rid}.1" if req.rid else "ABC-123.1"
            findings.append(Finding("U1", doc.path, f"{where} has no ID; start the title with e.g. {hint}"))
        elif req.rid is not None and not sid.startswith(f"{req.rid}."):
            findings.append(Finding("U1", doc.path, f"{where}: ID {sid} does not belong to requirement {req.rid}"))
        elif sid in seen:
            findings.append(Finding("U1", doc.path, f"{where}: ID {sid} already used in {seen[sid]}"))
        else:
            seen[sid] = doc.path
    return findings


def _check_doc(doc: SpecDoc, owners: _Owners, scenarios: dict[str, str]) -> list[Finding]:
    findings = []
    for req in doc.with_content():
        problem = _id_problem(req)
        if problem is None:
            problem = _clash(doc, req, owners)
        if problem is not None:
            findings.append(Finding("U1", doc.path, f"line {req.line}: {problem}"))
        elif req.rid is not None:
            owners.requirements.setdefault(req.rid, (doc.path, doc.capability, req.name))
        if not req.scenarios:
            hint = f"#### Scenario: {req.rid or 'ABC-123'}.1 ..."
            findings.append(
                Finding("U1", doc.path, f"line {req.line}: requirement {req.name!r} has no scenario ({hint})")
            )
        seen = scenarios
        if req.section == MODIFIED:
            # The block repeats the scenarios of the requirement it replaces: those IDs are not duplicates.
            seen = {sid: path for sid, path in scenarios.items() if not sid.startswith(f"{req.rid}.")}
        findings.extend(_scenario_findings(doc, req, seen))
        scenarios.update(seen)
    return findings


def check_ids(docs: list[SpecDoc]) -> RuleResult:
    """U1: one well-formed, unique ID per requirement, numbered scenarios, MODIFIED keeps the main spec's ID."""
    findings: list[Finding] = []
    main = _Owners()
    for doc in docs:
        if doc.change is None:
            findings.extend(_check_doc(doc, main, main.scenarios))
    # Deltas see the main specs and the other deltas of their own change, not other changes in flight.
    by_change: dict[str, _Owners] = {}
    for doc in docs:
        if doc.change is not None:
            owners = by_change.setdefault(doc.change, _Owners(dict(main.requirements), dict(main.scenarios)))
            findings.extend(_check_doc(doc, owners, owners.scenarios))
    findings.extend(_cross_change(by_change, main))
    findings.extend(_prefix_owners(docs))
    return RuleResult("U1", "requirements and scenarios carry unique IDs", findings)


def _cross_change(by_change: dict[str, _Owners], main: _Owners) -> list[Finding]:
    """Two changes in flight must not add the same new requirement ID (archive would merge them into one)."""
    first: dict[str, tuple[str, str]] = {}
    findings = []
    for change, owners in sorted(by_change.items()):
        for rid, (path, _, _) in owners.requirements.items():
            if rid in main.requirements:
                continue
            if rid in first and first[rid][0] != change:
                findings.append(Finding("U1", path, f"ID {rid} is also added by change {first[rid][0]!r}"))
            first.setdefault(rid, (change, path))
    return findings


def _prefix_owners(docs: list[SpecDoc]) -> list[Finding]:
    """An ID prefix belongs to one capability: two capabilities with one prefix make IDs ambiguous (ADR 0005)."""
    owner: dict[str, tuple[str, str]] = {}
    findings = []
    # Main specs claim their prefixes first, then deltas in path order.
    for doc in sorted(docs, key=lambda doc: (doc.change is not None, doc.path)):
        for req in doc.with_content():
            if req.rid is None:
                continue
            prefix = req.rid.rsplit("-", 1)[0]
            capability, path = owner.setdefault(prefix, (doc.capability, doc.path))
            if capability != doc.capability:
                message = f"line {req.line}: prefix {prefix} of {req.rid} belongs to capability {capability!r} ({path})"
                findings.append(Finding("U1", doc.path, message))
    return findings
