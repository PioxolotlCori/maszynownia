"""Output of `masz check`: one line per finding plus a summary, or the same as JSON."""

from __future__ import annotations

import json

from maszynownia.common import RuleResult, Status


def summary(results: list[RuleResult]) -> dict[str, int]:
    findings = [finding for result in results for finding in result.findings]
    return {
        "rules": len(results),
        "passed": sum(result.passed for result in results),
        "errors": sum(finding.status is Status.ERROR for finding in findings),
        "unmeasured": sum(finding.status is Status.UNMEASURED for finding in findings),
    }


def report(results: list[RuleResult], as_json: bool) -> None:
    totals = summary(results)
    if as_json:
        payload = {
            "ok": totals["errors"] == 0 and totals["unmeasured"] == 0,
            "summary": totals,
            "rules": [
                {
                    "code": result.code,
                    "title": result.title,
                    "passed": result.passed,
                    "findings": [
                        {"path": f.path, "message": f.message, "status": f.status.value} for f in result.findings
                    ],
                    "notes": result.notes,
                }
                for result in results
            ],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    for result in results:
        for finding in result.findings:
            print(finding.line())
        for note in result.notes:
            print(f"note {note}")
    print(
        f"masz check: {totals['passed']}/{totals['rules']} rules passed, "
        f"{totals['errors']} errors, {totals['unmeasured']} unmeasured"
    )
