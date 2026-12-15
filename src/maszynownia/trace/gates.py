"""U5 (accepted before built, unchanged since) and U6 (every delta scenario planned, closed changes done)."""

from __future__ import annotations

import re

from maszynownia.common import Finding, GitError, Repo, RuleResult, Status, TraceConfig, matches
from maszynownia.trace.acceptance import (
    ACCEPTANCE,
    STAGES,
    AcceptanceError,
    active_changes,
    change_dir,
    current_sums,
    drift,
    read_acceptance,
)
from maszynownia.trace.specs import ARCHIVE_DIR, SpecDoc

_TASK = re.compile(r"^[ \t]*[-*][ \t]+\[( |x|X)\][ \t]+(.*)$", re.MULTILINE)
_SCENARIO_REF = re.compile(r"(?<![\w.-])[A-Z][A-Z0-9]*-\d{3,}\.\d+(?!\w|\.\d)")


def _sum_findings(repo: Repo, change: str) -> tuple[list[Finding], set[str]]:
    """Checksum drift of an accepted change, and which stages are accepted."""
    path = change_dir(change) + ACCEPTANCE
    try:
        entries = read_acceptance(repo, change)
    except AcceptanceError as exc:
        return [Finding("U5", path, f"unreadable: {exc}")], set()
    if entries is None:
        return [], set()
    findings = []
    if "plan" in entries and "spec" not in entries:
        findings.append(Finding("U5", path, "plan accepted without an accepted spec"))
    for stage in STAGES:
        if stage in entries:
            for problem in drift(entries[stage].sha256, current_sums(repo, change, stage)):
                message = f"{problem} ({stage} accepted by {entries[stage].kto}); accept again: masz akceptuj {change}"
                findings.append(Finding("U5", change_dir(change) + problem.split(" ", 1)[0], message))
    return findings, set(entries)


def check_acceptance(repo: Repo, config: TraceConfig, base: str | None) -> RuleResult:
    """U5: accepted files match their checksums; a diff with code that touches a change needs both acceptances."""
    title = "changes with code are accepted and unchanged since"
    changes = active_changes(repo)
    findings: list[Finding] = []
    accepted: dict[str, set[str]] = {}
    for change in changes:
        drifted, stages = _sum_findings(repo, change)
        findings.extend(drifted)
        accepted[change] = stages
    if not changes:
        return RuleResult("U5", title, findings)
    if base is None:
        message = "active changes exist but no --base was given, cannot tell whether this diff builds code"
        return RuleResult("U5", title, [*findings, Finding("U5", "openspec/changes/", message, Status.UNMEASURED)])
    try:
        changed = repo.changed_since(base)
    except GitError as exc:
        message = f"cannot read base {base!r}: {exc}"
        return RuleResult("U5", title, [*findings, Finding("U5", "openspec/changes/", message, Status.UNMEASURED)])
    code = sorted(path for path in changed if matches(path, config.code))
    for change in changes:
        if not code or not any(path.startswith(change_dir(change)) for path in changed):
            continue
        for stage in STAGES:
            if stage not in accepted[change]:
                message = f"code changed ({code[0]}{', ...' if len(code) > 1 else ''}) without `{stage}` acceptance"
                findings.append(Finding("U5", change_dir(change), message))
    return RuleResult("U5", title, findings)


def _task_lines(text: str) -> list[tuple[bool, str]]:
    return [(match.group(1) != " ", match.group(2)) for match in _TASK.finditer(text)]


def task_progress(repo: Repo, change: str) -> tuple[int, int]:
    """(ticked, all) tasks in the change's tasks.md; (0, 0) without one."""
    path = change_dir(change) + "tasks.md"
    if path not in repo.files:
        return 0, 0
    tasks = _task_lines(repo.read(path))
    return sum(done for done, _ in tasks), len(tasks)


def _ids_outside_tasks(path: str, text: str) -> list[Finding]:
    """Scenario IDs on lines that are not `- [ ]` task lines (sub-bullets, prose): U6 does not count them."""
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        if _TASK.match(line):
            continue
        for sid in _SCENARIO_REF.findall(line):
            message = f"line {number}: scenario {sid} outside a task line does not count; name it on the `- [ ]` line"
            findings.append(Finding("U6", path, message))
    return findings


def uncovered_scenarios(repo: Repo, change: str, docs: list[SpecDoc]) -> list[Finding]:
    """U6 findings of one change: delta scenarios that no task line of its tasks.md names (none without tasks.md)."""
    tasks_path = change_dir(change) + "tasks.md"
    if tasks_path not in repo.files:
        return []
    text = repo.read(tasks_path)
    tasks = " ".join(task for _, task in _task_lines(text))
    findings = _ids_outside_tasks(tasks_path, text)
    for doc in docs:
        if doc.change != change:
            continue
        for req in doc.with_content():
            for scenario in req.scenarios:
                sid = scenario.sid
                if sid is not None and not re.search(rf"(?<![\w.-]){re.escape(sid)}(?!\w|\.\d)", tasks):
                    findings.append(Finding("U6", tasks_path, f"no task covers scenario {sid} ({doc.path})"))
    return findings


def _new_archives(repo: Repo, base: str | None) -> list[str]:
    """tasks.md of archived changes; with a base only those archived in this diff."""
    archived = [path for path in repo.files if path.startswith(ARCHIVE_DIR) and path.endswith("/tasks.md")]
    if base is None or not archived:
        return archived
    old = repo.files_at(base, ARCHIVE_DIR)
    return [path for path in archived if path not in old]


def check_tasks(repo: Repo, docs: list[SpecDoc], base: str | None) -> RuleResult:
    """U6: tasks.md names every scenario of the change's deltas; a change archived here has every task ticked."""
    title = "delta scenarios are planned, archived changes are done"
    findings = []
    for change in active_changes(repo):
        findings.extend(uncovered_scenarios(repo, change, docs))
    try:
        archives = _new_archives(repo, base)
    except GitError as exc:
        message = f"cannot read base {base!r}: {exc}"
        return RuleResult("U6", title, [*findings, Finding("U6", ARCHIVE_DIR, message, Status.UNMEASURED)])
    for path in archives:
        open_tasks = [text for done, text in _task_lines(repo.read(path)) if not done]
        if open_tasks:
            message = f"archived with {len(open_tasks)} open task(s), first: {open_tasks[0][:80]!r}"
            findings.append(Finding("U6", path, message))
    return RuleResult("U6", title, findings)
