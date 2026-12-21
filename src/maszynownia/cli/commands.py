"""The `masz` subcommands; each returns the process exit code."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

from maszynownia.cli.report import report
from maszynownia.common import (
    CONFIG_PATH,
    Config,
    ConfigError,
    Finding,
    GitError,
    Repo,
    RuleResult,
    Status,
    git,
    load_config,
    open_repo,
)
from maszynownia.layout import run_layout_rules
from maszynownia.trace import (
    AcceptanceError,
    accept,
    load_cases,
    pre_tool_use,
    render_status,
    run_trace_rules,
    status,
    status_payload,
    withdraw,
    write_baseline,
)
from maszynownia.turn import commit_guard
from maszynownia.versions import VersionsError, check_pins, load_versions, remote_tags

# `masz check --base` without a value: the config decides (origin/<[repo] default_branch>).
DEFAULT_BASE = "\0default-branch"


class SetupError(Exception):
    """The repository or its config cannot be read; carries the L0 result."""

    def __init__(self, result: RuleResult) -> None:
        super().__init__(result.title)
        self.result = result


def _open(root: Path) -> tuple[Repo, Config]:
    try:
        repo = open_repo(root)
    except GitError as exc:
        finding = Finding("L0", str(root), f"not a git work tree, nothing measured: {exc}", Status.UNMEASURED)
        raise SetupError(RuleResult("L0", "repository readable", [finding])) from exc
    try:
        return repo, load_config(repo.root)
    except ConfigError as exc:
        raise SetupError(RuleResult("L0", "config valid", [Finding("L0", CONFIG_PATH, str(exc))])) from exc


def check(args: argparse.Namespace) -> int:
    """Exit 1 on any error or unmeasured rule (not measured never means passed)."""
    try:
        repo, config = _open(args.root)
    except SetupError as exc:
        results = [exc.result]
    else:
        if args.local:
            config = dataclasses.replace(config, trace=dataclasses.replace(config.trace, junit="optional"))
        repo.main_ref = config.repo.default_base
        base = config.repo.default_base if args.base == DEFAULT_BASE else args.base
        results = _default_base_readable(repo, base) if args.base == DEFAULT_BASE else []
        results += run_layout_rules(repo, config.layout, base)
        results += run_trace_rules(repo, config.trace, base, args.junit, config.gates)
    report(results, args.json)
    return 0 if all(result.passed for result in results) else 1


def _default_base_readable(repo: Repo, base: str) -> list[RuleResult]:
    """`--base` without a value: say where the branch comes from when git cannot read it (L0)."""
    try:
        git(repo.root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    except GitError:
        message = (
            f'--base without a value means {base} ([repo] default_branch in {CONFIG_PATH}, default "main"), '
            "and git cannot read it: set [repo] default_branch or pass --base <revision>"
        )
        return [RuleResult("L0", "default branch readable", [Finding("L0", CONFIG_PATH, message, Status.UNMEASURED)])]
    return []


def _fail(exc: SetupError) -> int:
    for finding in exc.result.findings:
        print(finding.line(), file=sys.stderr)
    return 1


def baseline(args: argparse.Namespace) -> int:
    try:
        repo, config = _open(args.root)
    except SetupError as exc:
        return _fail(exc)
    count = write_baseline(repo, config.trace)
    print(f"masz baseline: {count} entries written to .masz/baseline.json (it may only shrink from now on)")
    return 0


def akceptuj(args: argparse.Namespace) -> int:
    try:
        repo, _ = _open(args.root)
    except SetupError as exc:
        return _fail(exc)
    try:
        if args.wycofaj:
            print(withdraw(repo, args.change, args.etap))
        elif not args.kto or not args.dowod:
            print("masz akceptuj: --kto and --dowod are required", file=sys.stderr)
            return 2
        else:
            print(accept(repo, args.change, args.etap, args.kto, args.dowod))
    except AcceptanceError as exc:
        print(f"masz akceptuj: {exc}", file=sys.stderr)
        return 1
    return 0


def _head(repo: Repo) -> str | None:
    try:
        return git(repo.root, "rev-parse", "HEAD").strip()
    except GitError:  # no commit yet
        return None


def _stan_json(args: argparse.Namespace) -> int:
    """Always one JSON document on stdout, also when nothing could be read (errors in data, not a traceback)."""
    try:
        repo, config = _open(args.root)
    except SetupError as exc:
        errors = [finding.line() for finding in exc.result.findings]
        print(json.dumps(status_payload(None, None, False, errors), indent=2, ensure_ascii=False))
        return 1
    cases, problem = load_cases(args.junit, config.trace) if args.junit else (None, None)
    state = status(repo, config.trace, cases)
    payload = status_payload(state, _head(repo), cases is not None, [problem] if problem else [])
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 1 if problem else 0


def stan(args: argparse.Namespace) -> int:
    if args.json:
        return _stan_json(args)
    try:
        repo, config = _open(args.root)
    except SetupError as exc:
        return _fail(exc)
    cases, problem = load_cases(args.junit, config.trace) if args.junit else (None, None)
    if problem is not None:
        print(f"masz stan: {problem}", file=sys.stderr)
        return 1
    print(render_status(status(repo, config.trace, cases)))
    return 0


def wersje(args: argparse.Namespace) -> int:
    """Exit 0 when every pin is the newest tag, 3 when one is dirty, 1 when one cannot be measured (ADR 0016).

    Dirty is 3, not 2: argparse exits 2 on a usage error, which must never read as "dirty"."""
    try:
        repo, _ = _open(args.root)
        states = check_pins(load_versions(repo), remote_tags(repo))
    except SetupError as exc:
        return _fail(exc)
    except VersionsError as exc:
        print(f"masz wersje: {exc}", file=sys.stderr)
        return 1
    if args.json:
        rows = [
            {"name": s.pin.name, "repo": s.pin.repo, "tag": s.pin.tag, "newest": s.newest, "state": s.state}
            | ({"error": s.error} if s.error else {})
            for s in states
        ]
        print(json.dumps({"pins": rows}, indent=2, ensure_ascii=False))
    else:
        for s in states:
            detail = s.error if s.error else (f"-> {s.newest}" if s.state == "dirty" else "newest")
            print(f"{s.pin.name} {s.pin.tag}: {s.state} ({detail})")
    if any(s.state == "unmeasured" for s in states):
        return 1
    return 3 if any(s.state == "dirty" for s in states) else 0


def hook(args: argparse.Namespace) -> int:
    """Claude Code PreToolUse protocol (H1, H2, H3): JSON on stdin; a deny decision on stdout, nothing to allow."""
    try:
        payload = json.loads(sys.stdin.read())
        if isinstance(payload, dict):
            reason = pre_tool_use(payload) or commit_guard(payload)
        else:
            reason = "hook input is not a JSON object"
    except json.JSONDecodeError as exc:
        reason = f"hook input is not JSON ({exc}); refusing because nothing could be checked"
    if reason is not None:
        decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
        print(json.dumps({"hookSpecificOutput": decision}, ensure_ascii=False))
    return 0
