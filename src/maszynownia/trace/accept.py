"""`masz akceptuj`: a human records acceptance of a change's spec or plan (ADR 0006)."""

from __future__ import annotations

from datetime import UTC, datetime

from maszynownia.common import Repo
from maszynownia.trace.acceptance import (
    ACCEPTANCE,
    AcceptanceError,
    Entry,
    active_changes,
    change_dir,
    current_sums,
    drift,
    read_acceptance,
    render_acceptance,
)
from maszynownia.trace.gates import uncovered_scenarios
from maszynownia.trace.ids import check_ids
from maszynownia.trace.specs import load_specs


def _spec_problems(repo: Repo, change: str, sums: dict[str, str]) -> list[str]:
    problems = []
    if "proposal.md" not in sums:
        problems.append("proposal.md is missing")
    if not any(name.startswith("specs/") for name in sums):
        problems.append("no delta spec under specs/<capability>/spec.md")
    docs = load_specs(repo)
    prefix = change_dir(change)
    problems.extend(f.line() for f in check_ids(docs).findings if f.path.startswith(prefix))
    return problems


def _plan_problems(repo: Repo, change: str, entries: dict[str, Entry], sums: dict[str, str]) -> list[str]:
    if "spec" not in entries:
        return ["the spec is not accepted yet (masz akceptuj --etap spec first)"]
    problems = drift(entries["spec"].sha256, current_sums(repo, change, "spec"))
    if "tasks.md" not in sums:
        problems.append("tasks.md is missing")
    problems.extend(f.line() for f in uncovered_scenarios(repo, change, load_specs(repo)))
    return problems


def _load(repo: Repo, change: str) -> dict[str, Entry]:
    if change not in active_changes(repo):
        raise AcceptanceError(f"no active change {change!r} under openspec/changes/")
    return read_acceptance(repo, change) or {}


def _save(repo: Repo, change: str, entries: dict[str, Entry]) -> None:
    path = repo.root / (change_dir(change) + ACCEPTANCE)
    if entries:
        path.write_text(render_acceptance(entries), encoding="utf-8")
    elif path.exists():
        path.unlink()


def accept(repo: Repo, change: str, stage: str, kto: str, dowod: str) -> str:
    """Record the acceptance with checksums of the accepted files; AcceptanceError when the stage is not ready."""
    if not kto.strip() or not dowod.strip():
        raise AcceptanceError("--kto and --dowod must not be empty")
    entries = _load(repo, change)
    sums = current_sums(repo, change, stage)
    problems = _spec_problems(repo, change, sums) if stage == "spec" else _plan_problems(repo, change, entries, sums)
    if problems:
        raise AcceptanceError(f"{stage} of {change!r} is not ready: " + "; ".join(problems))
    when = datetime.now(UTC).isoformat(timespec="seconds")
    entries[stage] = Entry(kto.strip(), when, dowod.strip(), sums)
    _save(repo, change, entries)
    return f"{change}: {stage} accepted by {kto.strip()} at {when} ({len(sums)} files: {', '.join(sorted(sums))})"


def withdraw(repo: Repo, change: str, stage: str) -> str:
    """Remove an acceptance (the spec takes the plan with it: a plan rests on the accepted spec)."""
    entries = _load(repo, change)
    removed = [name for name in (("spec", "plan") if stage == "spec" else ("plan",)) if entries.pop(name, None)]
    _save(repo, change, entries)
    return f"{change}: withdrawn {', '.join(removed) or 'nothing (not accepted)'}"
