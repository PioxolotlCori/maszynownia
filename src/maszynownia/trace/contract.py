"""`masz stan --json`: the versioned data contract for consumers such as a documentation site (ADR 0010).

Schema `masz-stan/1`. Adding a field keeps the version; removing or renaming a field, or changing its meaning or
the set of values of an enum (`stage`, `result`), bumps it. Consumers ignore unknown fields.
"""

from __future__ import annotations

from typing import Any

from maszynownia.trace.status import CapabilityState, ChangeState, ScenarioState, TestRef, TraceStatus

STATUS_SCHEMA = "masz-stan/1"


def _test(test: TestRef) -> dict[str, Any]:
    return {"path": test.path, "line": test.line, "test": test.test, "result": test.result}


def _scenario(scenario: ScenarioState) -> dict[str, Any]:
    return {"id": scenario.id, "name": scenario.name, "tests": [_test(test) for test in scenario.tests]}


def _capability(cap: CapabilityState) -> dict[str, Any]:
    requirements = [
        {"id": req.id, "name": req.name, "scenarios": [_scenario(s) for s in req.scenarios]} for req in cap.requirements
    ]
    return {"capability": cap.capability, "path": cap.path, "requirements": requirements}


def _coverage(scenarios: list[ScenarioState], with_results: bool) -> dict[str, int | None]:
    passed = sum(1 for s in scenarios if s.tests and all(t.result == "passed" for t in s.tests))
    return {
        "scenarios": len(scenarios),
        "with_test": sum(1 for s in scenarios if s.tests),
        "passed": passed if with_results else None,
    }


def _change(change: ChangeState, with_results: bool) -> dict[str, Any]:
    acceptances = {
        stage: {"kto": e.kto, "kiedy": e.kiedy, "dowod": e.dowod, "current": e.current, "problems": e.problems}
        for stage, e in change.acceptances.items()
    }
    tasks = None if change.tasks is None else {"done": change.tasks[0], "total": change.tasks[1]}
    return {
        "id": change.id,
        "title": change.title,
        "stage": change.stage,
        "stale": change.stale,
        "built": change.built,
        "acceptances": acceptances,
        "acceptance_error": change.acceptance_error,
        "tasks": tasks,
        "coverage": _coverage(change.scenarios, with_results),
        "scenarios": [_scenario(s) for s in change.scenarios],
    }


def status_payload(
    state: TraceStatus | None, head: str | None, with_results: bool, errors: list[str]
) -> dict[str, Any]:
    """The whole document; `state` is None when the repository could not be read (then `errors` says why)."""
    return {
        "schema": STATUS_SCHEMA,
        "head": head,
        "junit": with_results,
        "errors": errors,
        "capabilities": [_capability(cap) for cap in state.capabilities] if state else [],
        "changes": [_change(change, with_results) for change in state.changes] if state else [],
    }
