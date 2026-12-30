"""`.masz/baseline.json`: initial U2/U3/L7 debt that may only shrink (ADR 0002)."""

from __future__ import annotations

import json
from dataclasses import replace

from maszynownia.common import (
    CONFIG_PATH,
    ConfigError,
    Finding,
    GitError,
    Repo,
    RuleResult,
    Status,
    parse_architecture,
)

BASELINE_PATH = ".masz/baseline.json"
BASELINE_RULES = ("U2", "U3", "L7")
_ALWAYS = ("U2", "U3")  # named in messages of a repo without the opt-in rule

type Key = tuple[str, str, str]


class BaselineError(Exception):
    """The baseline file is not a JSON list of {code, path, key} entries for U2/U3/L7."""


def parse_baseline(text: str, named: tuple[str, ...] = _ALWAYS) -> set[Key]:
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
            raise BaselineError(f"entry {item!r}: only {', '.join(named)} may be in the baseline")
        keys.add((str(item["code"]), str(item["path"]), str(item["key"])))
    return keys


def _is_debt(finding: Finding) -> bool:
    """Only a measured violation with an identity can be debt: what was not measured can never be hidden."""
    return finding.code in BASELINE_RULES and finding.status is Status.ERROR and bool(finding.key)


def render_baseline(findings: list[Finding]) -> str:
    entries = sorted({(f.code, f.path, f.key) for f in findings if _is_debt(f)})
    payload = [{"code": code, "path": path, "key": key} for code, path, key in entries]
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _key(finding: Finding) -> Key:
    return (finding.code, finding.path, finding.key)


def _growth(repo: Repo, current: set[Key], base: str | None, named: tuple[str, ...]) -> tuple[list[Finding], list[str]]:
    """U0 findings for entries the base did not have, and notes for the reviewer."""
    if not current:
        return [], []
    if base is None:
        message = "baseline is not empty and no --base was given, cannot tell whether it grew"
        return [Finding("U0", BASELINE_PATH, message, Status.UNMEASURED)], []
    try:
        old_text = repo.read_at(base, BASELINE_PATH)
        old = parse_baseline(old_text, named) if old_text is not None else None
        adopting = old is None and repo.read_at(base, CONFIG_PATH) is None
    except (GitError, BaselineError) as exc:
        return [Finding("U0", BASELINE_PATH, f"cannot read the baseline at {base!r}: {exc}", Status.UNMEASURED)], []
    if adopting:
        return [], []  # adoption: the repo comes under the rules in this diff, the first baseline records its debt
    old = old or set()  # already under the rules without a baseline: every entry is new debt
    try:
        adopted = _adopted(repo, current - old, base)
    except (GitError, ConfigError) as exc:
        return [Finding("U0", BASELINE_PATH, f"cannot read the config at {base!r}: {exc}", Status.UNMEASURED)], []
    notes = []
    if adopted:
        notes.append(
            f"U0 {BASELINE_PATH}: {len(adopted)} old L7 gaps accepted into the baseline, "
            "because this diff turns the rule on"
        )
    grown = [
        Finding("U0", BASELINE_PATH, f"baseline grew: new entry {code} {path} {key}; fix it instead")
        for code, path, key in sorted(current - old - adopted)
    ]
    return grown, notes


def _adopted(repo: Repo, new: set[Key], base: str) -> set[Key]:
    """L7 is opt-in: the diff that turns it on records its debt, as adoption of the whole rule set does."""
    l7 = {entry for entry in new if entry[0] == "L7"}
    if not l7:
        return l7
    text = repo.read_at(base, CONFIG_PATH)
    return set() if text is not None and parse_architecture(text).enabled else l7


def _stale(entry: Key) -> Finding:
    code, path, key = entry
    message = f"{code} {path} {key} is no longer violated; remove it from the baseline"
    if code == "L7":
        message += f" (delete its entry from {BASELINE_PATH})"
    return Finding("U0", BASELINE_PATH, message)


def apply_baseline(repo: Repo, results: list[RuleResult], base: str | None) -> list[RuleResult]:
    """Drop baselined U2/U3/L7 findings; add U0 for a broken, grown or stale baseline."""
    title = "baseline only shrinks"
    if BASELINE_PATH not in repo.files:
        return [RuleResult("U0", title), *results]
    named = BASELINE_RULES if any(result.code == "L7" for result in results) else _ALWAYS
    try:
        baseline = parse_baseline(repo.read(BASELINE_PATH), named)
    except BaselineError as exc:
        return [RuleResult("U0", title, [Finding("U0", BASELINE_PATH, str(exc))]), *results]
    findings = [f for result in results for f in result.findings]
    live = {_key(finding) for finding in findings if _is_debt(finding)}
    # a rule that could not measure (or says it has nothing to compare) cannot say that an entry is fixed
    unknown = {f.code for f in findings if f.status is Status.UNMEASURED or (f.code == "L7" and not f.key)}
    own = [_stale(entry) for entry in sorted(baseline - live) if entry[0] not in unknown]
    grown, notes = _growth(repo, baseline, base, named)
    kept = [
        replace(result, findings=[f for f in result.findings if not (_is_debt(f) and _key(f) in baseline)])
        if result.code in BASELINE_RULES
        else result
        for result in results
    ]
    return [RuleResult("U0", title, [*own, *grown], notes), *kept]
