"""`masz akceptuj`: records the acceptance of a change's spec or plan, with evidence (ADR 0006, 0014).

Evidence is either an other-provider verdict file (`werdykt-<stage>.md`, any class; at Z3 with a security review,
ADR 0017) or the owner's answer in the conversation (message, quote, date; needed for customer production).
"""

from __future__ import annotations

import os
import re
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
from maszynownia.trace.described import description_problems, is_description
from maszynownia.trace.gates import uncovered_scenarios
from maszynownia.trace.ids import check_ids
from maszynownia.trace.provenance import verdict_entry_problems
from maszynownia.trace.specs import load_specs
from maszynownia.trace.verdict import names_verdict

# Set by whoever launches a stage session (zmiana, plan, buduj, zamknij, opisz): it never records an acceptance.
STAGE_SESSION_ENV = "MASZ_SESJA_ETAPU"

# The evidence names the owner's message (link, numeric ID or UUID), quotes the answer and dates it.
_MESSAGE = re.compile(
    r"https?://\S+|(?<![\d-])\d{6,}(?![\d-])|\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
)
_QUOTE = re.compile(r"„[^”]+”|“[^”]+”|\"[^\"]+\"")
_DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")


def stage_session() -> str | None:
    """The stage this process runs in (from STAGE_SESSION_ENV), None outside a stage session."""
    return os.environ.get(STAGE_SESSION_ENV) or None


def evidence_problems(dowod: str) -> list[str]:
    """What the evidence of an acceptance lacks: the owner's message, a quote of the answer, its date."""
    checks = (
        (_MESSAGE, "the owner's message (link or ID)"),
        (_QUOTE, "a quote of the answer („...”)"),
        (_DATE, "the date of the answer (YYYY-MM-DD)"),
    )
    return [what for pattern, what in checks if not pattern.search(dowod)]


def _spec_problems(repo: Repo, change: str, sums: dict[str, str]) -> list[str]:
    problems = []
    if "proposal.md" not in sums:
        problems.append("proposal.md is missing")
    if not any(name.startswith("specs/") for name in sums):
        problems.append("no delta spec under specs/<capability>/spec.md")
    docs = load_specs(repo)
    prefix = change_dir(change)
    problems.extend(f.line() for f in check_ids(docs).findings if f.path.startswith(prefix))
    if is_description(repo, change):
        problems.extend(f.line() for f in description_problems(repo, change))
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


def _refuse_in_stage_session() -> None:
    if (stage := stage_session()) is not None:
        raise AcceptanceError(
            f"refused in a stage session ({STAGE_SESSION_ENV}={stage}): the orchestrator records the acceptance "
            "outside the stage session, from an other-provider verdict or the owner's answer (ADR 0006, 0014, 0017)"
        )


def accept(repo: Repo, change: str, stage: str, kto: str, dowod: str) -> str:
    """Record the acceptance with checksums of the accepted files; AcceptanceError when the stage is not ready."""
    _refuse_in_stage_session()
    if not kto.strip():
        raise AcceptanceError("--kto must not be empty")
    entries = _load(repo, change)
    if names_verdict(dowod):
        if bad := verdict_entry_problems(repo, change, stage, dowod):
            raise AcceptanceError("--dowod: " + "; ".join(bad))
    elif missing := evidence_problems(dowod):
        raise AcceptanceError(
            "--dowod lacks "
            + ", ".join(missing)
            + f' (e.g. "<message ID>: „<answer>”, 2026-12-17"; or a verdict: werdykt-{stage}.md)'
        )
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
    _refuse_in_stage_session()
    entries = _load(repo, change)
    removed = [name for name in (("spec", "plan") if stage == "spec" else ("plan",)) if entries.pop(name, None)]
    _save(repo, change, entries)
    return f"{change}: withdrawn {', '.join(removed) or 'nothing (not accepted)'}"
