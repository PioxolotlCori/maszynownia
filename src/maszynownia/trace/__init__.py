"""Trace rules U0-U9: requirement -> scenario -> test -> result, and acceptance of changes (ADR 0002, 0005, 0006)."""

from __future__ import annotations

from pathlib import Path

from maszynownia.common import GatesConfig, Repo, RuleResult, TraceConfig
from maszynownia.trace.accept import accept, withdraw
from maszynownia.trace.acceptance import AcceptanceError
from maszynownia.trace.baseline import BASELINE_PATH, apply_baseline, render_baseline
from maszynownia.trace.contract import STATUS_SCHEMA, status_payload
from maszynownia.trace.coverage import check_markers_known, check_results, check_scenarios_tested
from maszynownia.trace.described import check_description
from maszynownia.trace.found import find_markers
from maszynownia.trace.gates import check_acceptance, check_tasks
from maszynownia.trace.hook import pre_tool_use
from maszynownia.trace.ids import check_ids
from maszynownia.trace.junit import Case, JunitError, read_junit
from maszynownia.trace.origin import check_origin
from maszynownia.trace.separation import check_separation
from maszynownia.trace.specs import load_specs
from maszynownia.trace.status import render_status, status


def load_cases(paths: list[Path], config: TraceConfig) -> tuple[list[Case] | None, str | None]:
    """JUnit cases of all reports; (None, reason) when U4 cannot measure, (None, None) when it may skip."""
    if not paths:
        if config.junit == "optional":
            return None, None
        return None, 'no JUnit report given (--junit); set [trace] junit = "optional" only for local runs'
    cases: list[Case] = []
    for path in paths:
        try:
            cases.extend(read_junit(path))
        except JunitError as exc:
            return None, str(exc)
    return cases, None


def _raw_rules(repo: Repo, config: TraceConfig, base: str | None, junit: list[Path]) -> list[RuleResult]:
    docs = load_specs(repo)
    markers = find_markers(repo, config)
    cases, unmeasured = load_cases(junit, config)
    return [
        check_ids(docs),
        check_scenarios_tested(docs, markers),
        check_markers_known(docs, markers),
        check_results(markers, cases, unmeasured),
        check_acceptance(repo, config, base),
        check_tasks(repo, docs, base, markers),
        check_origin(repo, base),
        check_description(repo, config, base),
    ]


def run_trace_rules(
    repo: Repo, config: TraceConfig, base: str | None, junit: list[Path], gates: GatesConfig | None = None
) -> list[RuleResult]:
    """Run U1-U9 with the baseline applied (U0 reports the baseline itself)."""
    results = apply_baseline(repo, _raw_rules(repo, config, base, junit), base)
    return [*results, check_separation(repo, config, gates or GatesConfig(), base)]


def write_baseline(repo: Repo, config: TraceConfig) -> int:
    """Record the current U2/U3 findings as the baseline; returns the number of entries."""
    results = _raw_rules(repo, config, None, [])
    findings = [finding for result in results for finding in result.findings]
    text = render_baseline(findings)
    (repo.root / BASELINE_PATH).parent.mkdir(parents=True, exist_ok=True)
    (repo.root / BASELINE_PATH).write_text(text, encoding="utf-8")
    return text.count('"code"')


__all__ = [
    "STATUS_SCHEMA",
    "AcceptanceError",
    "accept",
    "load_cases",
    "pre_tool_use",
    "render_status",
    "run_trace_rules",
    "status",
    "status_payload",
    "withdraw",
    "write_baseline",
]
