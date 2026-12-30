"""`masz akceptuj`: records who accepted the spec or plan of a change, with a note (ADR 0006, 0019, 0021).

The note (`--dowod`) is any text; for a Z3 change it also says the result of the security review. The checks guard
against a mistake: the model that wrote the change (its `Autorka:` line) does not accept it, and proposal.md says what
the owner was asked and when the change is shown (ADR 0020). CI does not repeat them. Another model than the author's
is enough for every class, whoever provides it.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from maszynownia.common import Repo
from maszynownia.trace.acceptance import (
    ACCEPTANCE,
    STAGES,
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
from maszynownia.trace.models import SAME, UNCLEAR, names_model
from maszynownia.trace.owner import plan_problems, spec_problems
from maszynownia.trace.security import security_problem
from maszynownia.trace.small import MODE_LINE, is_small, mode_problems, small_problems
from maszynownia.trace.specs import load_specs

_AUTHOR_FILES = ("stan.md", "proposal.md")
_AUTHOR_LINE = re.compile(r"^Autorka:(.*)$", re.IGNORECASE)
_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_SLASH = re.compile(r"\s*/\s*")
_SEPARATORS = re.compile(r"[\s,;()\[\]`\"'*]+")


def _author_lines(repo: Repo, change: str) -> list[str]:
    """Values of the `Autorka:` lines outside fenced code: of stan.md, else of proposal.md."""
    for name in _AUTHOR_FILES:
        path = change_dir(change) + name
        if path not in repo.files:
            continue
        found, fenced = [], False
        for line in repo.read(path).splitlines():
            if _FENCE.match(line):
                fenced = not fenced
            elif not fenced and (match := _AUTHOR_LINE.match(line)):
                found.append(match[1])
        if found:
            return found
    return []


def _words(text: str) -> list[str]:
    """Lowercase words of a name, without backticks, quotes, brackets and trailing punctuation."""
    words = (word.strip(".:") for word in _SEPARATORS.split(_SLASH.sub("/", text.lower())))
    return [word for word in words if word]


def _model(word: str) -> str:
    """The model without what stands before `/` (the provider), with `-` for `.` and `_`."""
    return word.rpartition("/")[2].replace(".", "-").replace("_", "-")


def _author_name(value: str) -> str | None:
    """The model an `Autorka:` value names: its `<provider>/<model>` word, else its only word; None for more."""
    words = _words(value)
    named = [word for word in words if "/" in word] or (words if len(words) == 1 else [])
    return named[0] if len(named) == 1 and "<" not in named[0] else None


def author_problem(repo: Repo, change: str, kto: str, option: str = "--kto") -> str | None:
    """Why `kto` may not accept the change: no readable `Autorka:` line, or `kto` names the author's model."""
    authors = [_author_name(value) for value in _author_lines(repo, change)]
    if not authors or None in authors:
        return (
            "no readable `Autorka: <provider>/<model>` line in stan.md or proposal.md (one model per line), "
            "so it cannot be told whether the author accepts her own change: add `Autorka: <provider>/<model>` to "
            "stan.md of the change (no acceptance covers that file)"
        )
    named = {_model(word) for word in _words(kto)}
    for author in filter(None, authors):
        model = _model(author)
        found = SAME if model in named else names_model(kto, author)
        if found == SAME:
            return f"{option} names the author's model {model!r}: another model than the author's reviews the change"
        if found == UNCLEAR:
            return (
                f"{option} cannot be told from the author's model {model!r}: write the whole name of the reviewing "
                "model in one word, as <provider>/<model>"
            )
    return None


def _spec_problems(repo: Repo, change: str, sums: dict[str, str]) -> list[str]:
    problems = []
    if "proposal.md" not in sums:
        problems.append("proposal.md is missing")
    else:
        problems.extend(spec_problems(repo, change))
    if not any(name.startswith("specs/") for name in sums):
        problems.append("no delta spec under specs/<capability>/spec.md")
    docs = load_specs(repo)
    prefix = change_dir(change)
    problems.extend(f.line() for f in check_ids(docs).findings if f.path.startswith(prefix))
    return problems


def _plan_problems(repo: Repo, change: str, sums: dict[str, str]) -> list[str]:
    problems = []
    if "tasks.md" not in sums:
        problems.append("tasks.md is missing")
    problems.extend(plan_problems(repo, change))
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


def _check_path(repo: Repo, change: str, stage: str | None) -> None:
    """A small change takes no `--etap`, a full one needs it."""
    small = is_small(repo, change)
    if small and stage is not None:
        raise AcceptanceError(
            f"{change!r} is a small change: one acceptance covers spec and plan, run without --etap "
            f"(or remove `{MODE_LINE}` from proposal.md to take the full path)"
        )
    if not small and stage is None:
        hints = mode_problems(repo, change) or ["pass --etap spec or --etap plan"]
        raise AcceptanceError(f"{change!r} is a full change: " + "; ".join(hints))


def _ready(repo: Repo, change: str, stage: str, entries: dict[str, Entry], sums: dict[str, str]) -> list[str]:
    if stage == "spec":
        return _spec_problems(repo, change, sums)
    if "spec" not in entries:
        return ["the spec is not accepted yet (masz akceptuj --etap spec first)"]
    return drift(entries["spec"].sha256, current_sums(repo, change, "spec")) + _plan_problems(repo, change, sums)


def _small_ready(repo: Repo, change: str, sums: dict[str, dict[str, str]]) -> list[str]:
    problems = _spec_problems(repo, change, sums["spec"]) + _plan_problems(repo, change, sums["plan"])
    return problems + small_problems(repo, change, load_specs(repo))


def accept(repo: Repo, change: str, stage: str | None, kto: str, dowod: str) -> str:
    """Record the acceptance with checksums of the accepted files; AcceptanceError when the stage is not ready.

    Without a stage (a small change) both entries are written at once, or none.
    """
    if not kto.strip():
        raise AcceptanceError("--kto must not be empty")
    if not dowod.strip():
        raise AcceptanceError("--dowod must not be empty: note the result of the review (or the owner's answer)")
    entries = _load(repo, change)
    if problem := author_problem(repo, change, kto):
        raise AcceptanceError(problem)
    _check_path(repo, change, stage)
    stages = STAGES if stage is None else (stage,)
    sums = {name: current_sums(repo, change, name) for name in stages}
    problems = _small_ready(repo, change, sums) if stage is None else _ready(repo, change, stage, entries, sums[stage])
    if problem := security_problem(repo, change, dowod):
        problems.append(problem)
    label = " and ".join(stages)
    if problems:
        raise AcceptanceError(f"{label} of {change!r} is not ready: " + "; ".join(problems))
    when = datetime.now(UTC).isoformat(timespec="seconds")
    if stage == "spec" and "spec" in entries and entries["spec"].sha256 != sums["spec"]:
        entries.pop("plan", None)  # a plan rests on the spec it was accepted with, also one of a former small change
    for name in stages:
        entries[name] = Entry(kto.strip(), when, dowod.strip(), sums[name])
    _save(repo, change, entries)
    files = sorted(name for part in sums.values() for name in part)
    return f"{change}: {label} accepted by {kto.strip()} at {when} ({len(files)} files: {', '.join(files)})"


def withdraw(repo: Repo, change: str, stage: str | None) -> str:
    """Remove an acceptance (the spec takes the plan with it: a plan rests on the accepted spec)."""
    entries = _load(repo, change)
    _check_path(repo, change, stage)
    names = ("plan",) if stage == "plan" else STAGES
    removed = [name for name in names if entries.pop(name, None)]
    _save(repo, change, entries)
    return f"{change}: withdrawn {', '.join(removed) or 'nothing (not accepted)'}"
