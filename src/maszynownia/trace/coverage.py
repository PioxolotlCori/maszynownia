"""U2-U4: scenario -> test -> JUnit result, in both directions."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from maszynownia.common import Finding, RuleResult, Status
from maszynownia.trace.godot import ended, godot_cases
from maszynownia.trace.junit import Case, Outcome
from maszynownia.trace.markers import Marker
from maszynownia.trace.rust import rust_cases, rust_problem
from maszynownia.trace.specs import SCENARIO_ID, SpecDoc, known_scenarios


def check_scenarios_tested(docs: list[SpecDoc], markers: list[Marker]) -> RuleResult:
    """U2: every scenario of a main spec has at least one test carrying its ID."""
    marked = {marker.sid for marker in markers}
    findings = [
        Finding("U2", doc.path, f"scenario {scenario.sid} has no test with the marker `spec: {scenario.sid}`", key=sid)
        for doc in docs
        if doc.change is None
        for req in doc.with_content()
        for scenario in req.scenarios
        if (sid := scenario.sid) is not None and sid not in marked
    ]
    return RuleResult("U2", "every scenario has a test", findings)


def check_markers_known(docs: list[SpecDoc], markers: list[Marker]) -> RuleResult:
    """U3: every marker names a scenario that exists in a main spec or in a delta of an active change."""
    known = known_scenarios(docs)
    findings = []
    for marker in markers:
        if not SCENARIO_ID.match(marker.sid):
            message = (
                f"line {marker.line}: `spec: {marker.sid}` names a requirement; name a scenario (e.g. {marker.sid}.1)"
            )
            findings.append(Finding("U3", marker.path, message, key=marker.sid))
        elif marker.sid not in known:
            message = f"line {marker.line}: `spec: {marker.sid}` names no scenario in openspec/ (orphaned test)"
            findings.append(Finding("U3", marker.path, message, key=marker.sid))
    return RuleResult("U3", "every test marker names an existing scenario", findings)


def cases_for(marker: Marker, cases: list[Case]) -> list[Case]:
    """JUnit cases of a marked test: Rust and GDScript exactly (binary or script, and full name), else the ID in the
    case name or the test name in the same file/module."""
    if marker.rust is not None:
        return rust_cases(marker.rust, cases)
    if marker.godot is not None:
        return godot_cases(marker.godot, cases)
    stem = PurePosixPath(marker.path).stem
    in_name = re.compile(rf"(?<![\w.-]){re.escape(marker.sid)}(?!\w|\.\d)")
    found = [case for case in cases if in_name.search(case.name)]
    if marker.test is None:
        return found
    same_test = [case for case in cases if case not in found and marker.test in (case.base_name, case.name)]
    return found + [case for case in same_test if case.file == marker.path or stem in case.classname.split(".")]


def blocked(marker: Marker) -> str | None:
    """Why a marked test cannot pass whatever the report says (no package or project, ignored, ambiguous), or None."""
    if marker.godot is not None:
        return marker.godot.problem or None
    return rust_problem(marker.rust) if marker.rust is not None else None


def _outcome(case: Case) -> str:
    return case.outcome.value


def _finding(marker: Marker, cases: list[Case]) -> Finding | None:
    test = marker.test or f"line {marker.line}"
    problem = blocked(marker)
    if problem is not None:
        return Finding("U4", marker.path, f"test {test} (spec: {marker.sid}) {problem}")
    matched = cases_for(marker, cases)
    if not matched:
        return Finding("U4", marker.path, f"test {test} (spec: {marker.sid}) is not in the JUnit report")
    label = ended if marker.godot is not None else _outcome
    bad = sorted({label(case) for case in matched if case.outcome is not Outcome.PASSED})
    if bad:
        return Finding("U4", marker.path, f"test {test} (spec: {marker.sid}) did not pass: {', '.join(bad)}")
    return None


def check_results(markers: list[Marker], cases: list[Case] | None, unmeasured: str | None) -> RuleResult:
    """U4: each marked test is in the JUnit report and passed (not skipped, failed, missing, ignored, ambiguous)."""
    title = "marked tests passed in JUnit"
    if not markers:
        return RuleResult("U4", title)
    if cases is None:
        if unmeasured is None:
            return RuleResult("U4", title + " (not measured: [trace] junit = optional)")
        return RuleResult("U4", title, [Finding("U4", "--junit", unmeasured, Status.UNMEASURED)])
    found = [_finding(marker, cases) for marker in markers]
    return RuleResult("U4", title, [finding for finding in found if finding is not None])
