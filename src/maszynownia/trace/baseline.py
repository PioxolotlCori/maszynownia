"""`.masz/baseline.json`: initial U2/U3 debt that may only shrink (ADR 0002)."""

from __future__ import annotations

import json
from dataclasses import replace

from maszynownia.common import CONFIG_PATH, Finding, GitError, Repo, RuleResult, Status

BASELINE_PATH = ".masz/baseline.json"
BASELINE_RULES = ("U2", "U3")

type Key = tuple[str, str, str]


class BaselineError(Exception):
    """The baseline file is not a JSON list of {code, path, key} entries for U2/U3."""


def parse_baseline(text: str) -> set[Key]:
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BaselineError(f"not JSON: {exc}") from exc
    if not isinstance(raw, list):
        raise BaselineError("expected a JSON list")
    keys: set[Key] = set()
    for item in raw:
        if not isinstance(item, dict) or set(item) != {"code", "path", "key"}:
            raise BaselineError(f"entry {item!r} must have exactly code, path and key")
        if item["code"] not in BASELINE_RULES:
            raise BaselineError(f"entry {item!r}: only {', '.join(BASELINE_RULES)} may be in the baseline")
        keys.add((str(item["code"]), str(item["path"]), str(item["key"])))
    return keys


def render_baseline(findings: list[Finding]) -> str:
    entries = sorted({(f.code, f.path, f.key) for f in findings if f.code in BASELINE_RULES})
    payload = [{"code": code, "path": path, "key": key} for code, path, key in entries]
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _key(finding: Finding) -> Key:
    return (finding.code, finding.path, finding.key)


def _growth(repo: Repo, current: set[Key], base: str | None) -> list[Finding]:
    if not current:
        return []
    if base is None:
        message = "baseline is not empty and no --base was given, cannot tell whether it grew"
        return [Finding("U0", BASELINE_PATH, message, Status.UNMEASURED)]
    try:
        old_text = repo.read_at(base, BASELINE_PATH)
        old = parse_baseline(old_text) if old_text is not None else None
        adopting = old is None and repo.read_at(base, CONFIG_PATH) is None
    except (GitError, BaselineError) as exc:
        return [Finding("U0", BASELINE_PATH, f"cannot read the baseline at {base!r}: {exc}", Status.UNMEASURED)]
    if adopting:
        return []  # adoption: the repo comes under the rules in this diff, the first baseline records its debt
    old = old or set()  # already under the rules without a baseline: every entry is new debt
    return [
        Finding("U0", BASELINE_PATH, f"baseline grew: new entry {code} {path} {key}; fix it instead")
        for code, path, key in sorted(current - old)
    ]


def apply_baseline(repo: Repo, results: list[RuleResult], base: str | None) -> list[RuleResult]:
    """Drop baselined U2/U3 findings; add U0 for a broken, grown or stale baseline."""
    title = "baseline only shrinks"
    if BASELINE_PATH not in repo.files:
        return [RuleResult("U0", title), *results]
    try:
        baseline = parse_baseline(repo.read(BASELINE_PATH))
    except BaselineError as exc:
        return [RuleResult("U0", title, [Finding("U0", BASELINE_PATH, str(exc))]), *results]
    findings = [f for result in results if result.code in BASELINE_RULES for f in result.findings]
    live = {_key(finding) for finding in findings}
    own = [
        Finding("U0", BASELINE_PATH, f"{code} {path} {key} is no longer violated; remove it from the baseline")
        for code, path, key in sorted(baseline - live)
    ]
    own.extend(_growth(repo, baseline, base))
    kept = [
        replace(result, findings=[f for f in result.findings if _key(f) not in baseline])
        if result.code in BASELINE_RULES
        else result
        for result in results
    ]
    return [RuleResult("U0", title, own), *kept]
