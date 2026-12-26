"""U5 (accepted before built, unchanged since, also when archived) and U6 (scenarios planned, ticked ones tested,
built changes closed, closed changes done, with a review note)."""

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
from maszynownia.trace.markers import Marker
from maszynownia.trace.origin import new_archives
from maszynownia.trace.small import (
    delta_docs,
    delta_paths,
    is_small,
    mode_problems,
    only_adds,
    small_problems,
)
from maszynownia.trace.specs import ARCHIVE_DIR, SpecDoc

_TASK = re.compile(r"^[ \t]*[-*][ \t]+\[( |x|X)\][ \t]+(.*)$", re.MULTILINE)
_REVIEW_NOTES = ("recenzja.md", "werdykty.md")  # the second name: changes archived before ADR 0019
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


def _small_findings(repo: Repo, change: str) -> list[Finding]:
    """A small change meets its conditions, whoever wrote its acceptance."""
    problems = mode_problems(repo, change)
    if is_small(repo, change):
        problems += small_problems(repo, change, delta_docs(repo, change))
    return [Finding("U5", change_dir(change) + "proposal.md", problem) for problem in problems]


def _unplanned(repo: Repo, change: str, builds: bool) -> list[Finding]:
    """A delta without tasks.md would skip the plan acceptance: allowed only for added requirements without code."""
    if change_dir(change) + "tasks.md" in repo.files or not delta_paths(repo, change):
        return []
    if not builds and only_adds(repo, change):
        return []
    message = (
        "archived with a delta spec and no tasks.md; only a diff without code that just adds requirements "
        "may skip the plan"
    )
    return [Finding("U5", change_dir(change), message)]


def _archive_findings(repo: Repo, config: TraceConfig, base: str | None) -> list[Finding]:
    """Changes archived in this diff carry their acceptances (spec; plan when planned), unchanged since."""
    findings = []
    changes = new_archives(repo, base)
    builds = base is not None and bool(changes) and any(matches(p, config.code) for p in repo.changed_since(base))
    for change in changes:
        drifted, stages = _sum_findings(repo, change)
        findings.extend(drifted)
        findings.extend(_small_findings(repo, change))
        if base is not None:  # without a base old archives cannot be told from new ones
            findings.extend(_unplanned(repo, change, builds))
        planned = change_dir(change) + "tasks.md" in repo.files
        missing = [stage for stage in STAGES if stage not in stages and (stage == "spec" or planned)]
        if missing:
            message = f"archived without `{'` and `'.join(missing)}` acceptance; archive only accepted changes"
            findings.append(Finding("U5", change_dir(change), message))
    return findings


def check_acceptance(repo: Repo, config: TraceConfig, base: str | None) -> RuleResult:
    """U5: accepted files match their checksums; a diff with code that touches a change needs both acceptances."""
    title = "changes with code are accepted and unchanged since"
    changes = active_changes(repo)
    try:
        findings = _archive_findings(repo, config, base)
    except GitError as exc:
        findings = [Finding("U5", ARCHIVE_DIR, f"cannot read base {base!r}: {exc}", Status.UNMEASURED)]
    accepted: dict[str, set[str]] = {}
    for change in changes:
        drifted, stages = _sum_findings(repo, change)
        findings.extend(drifted)
        findings.extend(_small_findings(repo, change))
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


def untested_scenarios(repo: Repo, change: str, docs: list[SpecDoc], marked: set[str]) -> list[Finding]:
    """U6 findings of one change: delta scenarios named on a ticked task that no test marker carries."""
    path = change_dir(change) + "tasks.md"
    if path not in repo.files:
        return []
    ticked = {sid for done, task in _task_lines(repo.read(path)) if done for sid in _SCENARIO_REF.findall(task)}
    planned = [
        scenario.sid for doc in docs if doc.change == change for req in doc.with_content() for scenario in req.scenarios
    ]
    return [
        Finding(
            "U6",
            path,
            f"scenario {sid} is on a ticked task but has no test with the marker; untick the task or add the test",
        )
        for sid in dict.fromkeys(planned)
        if sid in ticked and sid not in marked
    ]


def _new_archives(repo: Repo, base: str | None) -> list[str]:
    """tasks.md of archived changes; with a base only those archived in this diff."""
    archived = [path for path in repo.files if path.startswith(ARCHIVE_DIR) and path.endswith("/tasks.md")]
    if base is None or not archived:
        return archived
    old = repo.files_at(base, ARCHIVE_DIR)
    return [path for path in archived if path not in old]


def check_tasks(repo: Repo, docs: list[SpecDoc], base: str | None, markers: list[Marker]) -> RuleResult:
    """U6: tasks.md names every scenario of the change's deltas, ticked ones have a test; an archive is done."""
    title = "delta scenarios are planned and tested when ticked, archived changes are done"
    findings = []
    marked = {marker.sid for marker in markers}
    for change in active_changes(repo):
        findings.extend(uncovered_scenarios(repo, change, docs))
        findings.extend(untested_scenarios(repo, change, docs, marked))
        done, total = task_progress(repo, change)
        if total and done == total:
            message = f"all {total} task(s) done: the change is built; close it (`zamknij`, archive) before merging"
            findings.append(Finding("U6", change_dir(change) + "tasks.md", message))
    try:
        archives = _new_archives(repo, base)
    except GitError as exc:
        message = f"cannot read base {base!r}: {exc}"
        return RuleResult("U6", title, [*findings, Finding("U6", ARCHIVE_DIR, message, Status.UNMEASURED)])
    for path in archives:
        tasks = _task_lines(repo.read(path))
        open_tasks = [text for done, text in tasks if not done]
        if open_tasks:
            message = f"archived with {len(open_tasks)} open task(s), first: {open_tasks[0][:80]!r}"
            findings.append(Finding("U6", path, message))
        findings.extend(_review_findings(repo, path.removesuffix("tasks.md")))
    return RuleResult("U6", title, findings)


def _has_text(repo: Repo, path: str) -> bool:
    """The file exists and says something besides headings and blank lines."""
    if path not in repo.files:
        return False
    lines = (line.strip("\ufeff \t") for line in repo.read(path).splitlines())
    return any(line and not line.startswith("#") for line in lines)


def _review_findings(repo: Repo, archive: str) -> list[Finding]:
    """An archived change has a note of the review of its diff; what the note says is not checked (ADR 0019)."""
    if any(_has_text(repo, archive + name) for name in _REVIEW_NOTES):
        return []
    message = "missing or empty: an archived change notes who reviewed its diff and with what result"
    return [Finding("U6", archive + _REVIEW_NOTES[0], message)]
