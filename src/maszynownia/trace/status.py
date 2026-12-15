"""`masz stan`: capability -> requirements -> scenarios -> tests -> JUnit result, plus open changes and their stage."""

from __future__ import annotations

from dataclasses import dataclass, field

from maszynownia.common import Repo, TraceConfig
from maszynownia.trace.acceptance import (
    STAGES,
    AcceptanceError,
    active_changes,
    current_sums,
    drift,
    read_acceptance,
)
from maszynownia.trace.coverage import cases_for
from maszynownia.trace.gates import task_progress
from maszynownia.trace.junit import Case, Outcome
from maszynownia.trace.markers import Marker, find_markers
from maszynownia.trace.specs import Scenario, SpecDoc, load_specs


@dataclass
class TestRef:
    path: str
    line: int
    test: str | None
    result: str  # passed | failed | skipped | missing (not in JUnit) | unknown (no JUnit given)


@dataclass
class ScenarioState:
    id: str | None
    name: str
    tests: list[TestRef] = field(default_factory=list)


@dataclass
class RequirementState:
    id: str | None
    name: str
    scenarios: list[ScenarioState] = field(default_factory=list)


@dataclass
class CapabilityState:
    capability: str
    path: str
    requirements: list[RequirementState] = field(default_factory=list)


@dataclass
class ChangeState:
    id: str
    stage: str  # draft | spec accepted | plan accepted | broken acceptance
    accepted_by: dict[str, str] = field(default_factory=dict)
    tasks_done: int = 0
    tasks_total: int = 0
    problems: list[str] = field(default_factory=list)
    scenarios: list[ScenarioState] = field(default_factory=list)  # delta scenarios -> tests -> results


@dataclass
class TraceStatus:
    capabilities: list[CapabilityState]
    changes: list[ChangeState]


def _result(marker: Marker, cases: list[Case] | None) -> str:
    if cases is None:
        return "unknown"
    outcomes = {case.outcome for case in cases_for(marker, cases)}
    if not outcomes:
        return "missing"
    for outcome in (Outcome.FAILED, Outcome.SKIPPED):
        if outcome in outcomes:
            return outcome.value
    return Outcome.PASSED.value


def _scenario(scenario: Scenario, markers: list[Marker], cases: list[Case] | None) -> ScenarioState:
    tests = [
        TestRef(m.path, m.line, m.test, _result(m, cases))
        for m in markers
        if scenario.sid is not None and m.sid == scenario.sid
    ]
    return ScenarioState(scenario.sid, scenario.name, tests)


def _capability(doc: SpecDoc, markers: list[Marker], cases: list[Case] | None) -> CapabilityState:
    state = CapabilityState(doc.capability, doc.path)
    for req in doc.with_content():
        req_state = RequirementState(req.rid, req.name)
        req_state.scenarios.extend(_scenario(scenario, markers, cases) for scenario in req.scenarios)
        state.requirements.append(req_state)
    return state


def _change(repo: Repo, change: str, deltas: list[ScenarioState]) -> ChangeState:
    done, total = task_progress(repo, change)
    try:
        entries = read_acceptance(repo, change) or {}
    except AcceptanceError as exc:
        return ChangeState(change, "broken acceptance", {}, done, total, [str(exc)], deltas)
    problems = [
        f"{stage}: {problem}"
        for stage in STAGES
        if stage in entries
        for problem in drift(entries[stage].sha256, current_sums(repo, change, stage))
    ]
    stage = "plan accepted" if "plan" in entries else "spec accepted" if "spec" in entries else "draft"
    accepted_by = {name: f"{e.kto}, {e.kiedy}, {e.dowod}" for name, e in entries.items()}
    return ChangeState(change, stage, accepted_by, done, total, problems, deltas)


def _delta_scenarios(
    docs: list[SpecDoc], change: str, markers: list[Marker], cases: list[Case] | None
) -> list[ScenarioState]:
    """Scenarios of the change's ADDED/MODIFIED blocks with their tests, so coverage is visible while building."""
    return [
        _scenario(scenario, markers, cases)
        for doc in docs
        if doc.change == change
        for req in doc.with_content()
        for scenario in req.scenarios
    ]


def status(repo: Repo, config: TraceConfig, cases: list[Case] | None) -> TraceStatus:
    """The whole trace of the repository."""
    docs = load_specs(repo)
    markers = find_markers(repo, config)
    return TraceStatus(
        [_capability(doc, markers, cases) for doc in docs if doc.change is None],
        [_change(repo, change, _delta_scenarios(docs, change, markers, cases)) for change in active_changes(repo)],
    )


def _render_scenario(scenario: ScenarioState, indent: str) -> list[str]:
    lines = [f"{indent}{scenario.id or '(no ID)'} {scenario.name}"]
    lines.extend(f"{indent}  {t.path}::{t.test or f'line {t.line}'}  {t.result}" for t in scenario.tests)
    if not scenario.tests:
        lines.append(f"{indent}  (no test)")
    return lines


def render_status(state: TraceStatus) -> str:
    lines = []
    for cap in state.capabilities:
        lines.append(f"{cap.capability} ({cap.path})")
        for req in cap.requirements:
            lines.append(f"  {req.id or '(no ID)'} {req.name}")
            for scenario in req.scenarios:
                lines.extend(_render_scenario(scenario, "    "))
    lines.append("changes:" if state.changes else "changes: none open")
    for change in state.changes:
        lines.append(f"  {change.id}: {change.stage}, tasks {change.tasks_done}/{change.tasks_total}")
        lines.extend(f"    {stage} accepted: {who}" for stage, who in change.accepted_by.items())
        lines.extend(f"    ! {problem}" for problem in change.problems)
        if change.scenarios:
            tested = sum(1 for scenario in change.scenarios if scenario.tests)
            lines.append(f"    delta scenarios: {tested}/{len(change.scenarios)} with a test")
        for scenario in change.scenarios:
            lines.extend(_render_scenario(scenario, "      "))
    return "\n".join(lines)
