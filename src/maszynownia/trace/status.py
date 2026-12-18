"""`masz stan`: capability -> requirements -> scenarios -> tests -> JUnit result, plus open changes and their stage."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from maszynownia.common import Repo, TraceConfig
from maszynownia.trace.acceptance import (
    AcceptanceError,
    active_changes,
    change_dir,
    current_sums,
    drift,
    read_acceptance,
)
from maszynownia.trace.coverage import blocked, cases_for
from maszynownia.trace.found import find_markers
from maszynownia.trace.gates import task_progress
from maszynownia.trace.junit import Case, Outcome
from maszynownia.trace.markers import Marker
from maszynownia.trace.provenance import verdict_entry_problems
from maszynownia.trace.specs import Scenario, SpecDoc, load_specs
from maszynownia.trace.verdict import names_verdict

_H1 = re.compile(r"^# +(.+)$", re.MULTILINE)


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


# Stage of an open change as `masz stan` computes it; the IDs are part of the `masz stan --json` contract (ADR 0010).
CHANGE_STAGES = {
    "draft": "draft",
    "spec_accepted": "spec accepted",
    "plan_accepted": "plan accepted",
    "unreadable": "broken acceptance",
}


@dataclass
class AcceptanceState:
    kto: str
    kiedy: str
    dowod: str
    current: bool  # False when an accepted file changed, appeared or disappeared after the acceptance
    problems: list[str] = field(default_factory=list)


@dataclass
class ChangeState:
    id: str
    title: str | None  # H1 of proposal.md
    stage: str  # a key of CHANGE_STAGES
    acceptances: dict[str, AcceptanceState] = field(default_factory=dict)
    acceptance_error: str | None = None  # akceptacja.yaml cannot be read (stage `unreadable`)
    tasks: tuple[int, int] | None = None  # (ticked, all); None without tasks.md
    scenarios: list[ScenarioState] = field(default_factory=list)  # delta scenarios -> tests -> results

    @property
    def built(self) -> bool:
        """Every task is ticked: the change waits for `zamknij` (archive), it must not stay open on the target."""
        return self.tasks is not None and self.tasks[1] > 0 and self.tasks[0] == self.tasks[1]

    @property
    def stale(self) -> bool:
        return any(not entry.current for entry in self.acceptances.values())


@dataclass
class TraceStatus:
    capabilities: list[CapabilityState]
    changes: list[ChangeState]


def _result(marker: Marker, cases: list[Case] | None) -> str:
    """The same verdict as U4: an ignored Rust test is `skipped`, one U4 cannot place or tell apart is `missing`."""
    if marker.rust is not None and marker.rust.ignored and not marker.rust.problem:
        return Outcome.SKIPPED.value
    if blocked(marker) is not None:
        return "missing"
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


def _title(repo: Repo, change: str) -> str | None:
    path = change_dir(change) + "proposal.md"
    if path not in repo.files:
        return None
    match = _H1.search(repo.read(path))
    return match.group(1).strip() if match else None


def _change(repo: Repo, change: str, deltas: list[ScenarioState]) -> ChangeState:
    has_tasks = change_dir(change) + "tasks.md" in repo.files
    state = ChangeState(change, _title(repo, change), "draft", tasks=task_progress(repo, change) if has_tasks else None)
    state.scenarios = deltas
    try:
        entries = read_acceptance(repo, change) or {}
    except AcceptanceError as exc:
        state.stage, state.acceptance_error = "unreadable", str(exc)
        return state
    for name, entry in entries.items():
        problems = drift(entry.sha256, current_sums(repo, change, name))
        if names_verdict(entry.dowod):  # the same verdict checks as U5 (N4)
            problems += verdict_entry_problems(repo, change, name, entry.dowod)
        state.acceptances[name] = AcceptanceState(entry.kto, entry.kiedy, entry.dowod, not problems, problems)
    if "plan" in entries:
        state.stage = "plan_accepted"
    elif "spec" in entries:
        state.stage = "spec_accepted"
    return state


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
        done, total = change.tasks or (0, 0)
        built = "built, close it (zamknij); " if change.built else ""
        lines.append(f"  {change.id}: {built}{CHANGE_STAGES[change.stage]}, tasks {done}/{total}")
        for stage, entry in change.acceptances.items():
            lines.append(f"    {stage} accepted: {entry.kto}, {entry.kiedy}, {entry.dowod}")
            lines.extend(f"    ! {stage}: {problem}" for problem in entry.problems)
        if change.acceptance_error is not None:
            lines.append(f"    ! {change.acceptance_error}")
        if change.scenarios:
            tested = sum(1 for scenario in change.scenarios if scenario.tests)
            lines.append(f"    delta scenarios: {tested}/{len(change.scenarios)} with a test")
        for scenario in change.scenarios:
            lines.extend(_render_scenario(scenario, "      "))
    return "\n".join(lines)
