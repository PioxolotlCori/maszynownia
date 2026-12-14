"""Command line entry point `masz` (composition root: wires common and the rule modules)."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from maszynownia.common import (
    CONFIG_PATH,
    ConfigError,
    Finding,
    GitError,
    RuleResult,
    Status,
    load_config,
    open_repo,
)
from maszynownia.layout import run_layout_rules


def _version() -> str:
    try:
        return version("maszynownia")
    except PackageNotFoundError:
        return "unknown"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="masz", description="maszynownia: SDLC rules checker")
    parser.add_argument("--version", action="version", version=f"masz {_version()}")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check the repository against the maszynownia rules")
    check.add_argument("--base", help="git revision to diff against (rules about new files need it)")
    check.add_argument("--json", action="store_true", help="machine-readable output")
    check.add_argument("--root", type=Path, default=Path(), help="directory inside the repository (default: .)")
    return parser


def _collect(root: Path, base: str | None) -> list[RuleResult]:
    try:
        repo = open_repo(root)
    except GitError as exc:
        finding = Finding("L0", str(root), f"not a git work tree, nothing measured: {exc}", Status.UNMEASURED)
        return [RuleResult("L0", "repository readable", [finding])]
    try:
        config = load_config(repo.root)
    except ConfigError as exc:
        return [RuleResult("L0", "config valid", [Finding("L0", CONFIG_PATH, str(exc))])]
    return run_layout_rules(repo, config.layout, base)


def _summary(results: list[RuleResult]) -> dict[str, int]:
    findings = [finding for result in results for finding in result.findings]
    return {
        "rules": len(results),
        "passed": sum(result.passed for result in results),
        "errors": sum(finding.status is Status.ERROR for finding in findings),
        "unmeasured": sum(finding.status is Status.UNMEASURED for finding in findings),
    }


def _report(results: list[RuleResult], as_json: bool) -> None:
    summary = _summary(results)
    if as_json:
        payload = {
            "ok": summary["errors"] == 0 and summary["unmeasured"] == 0,
            "summary": summary,
            "rules": [
                {
                    "code": result.code,
                    "title": result.title,
                    "passed": result.passed,
                    "findings": [
                        {"path": f.path, "message": f.message, "status": f.status.value} for f in result.findings
                    ],
                }
                for result in results
            ],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    for result in results:
        for finding in result.findings:
            print(finding.line())
    print(
        f"masz check: {summary['passed']}/{summary['rules']} rules passed, "
        f"{summary['errors']} errors, {summary['unmeasured']} unmeasured"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run `masz`; exit 1 on any error or unmeasured rule (not measured never means passed)."""
    args = _parser().parse_args(argv)
    results = _collect(args.root, args.base)
    _report(results, args.json)
    return 0 if all(result.passed for result in results) else 1
