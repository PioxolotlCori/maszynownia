"""`masz akceptuj`: records who accepted the spec or plan of a change, with a note (ADR 0006, 0019).

The note (`--dowod`) is any text and is not verified. The one check is a guard against a mistake: the model that wrote
the change (its `Autorka:` line) does not accept it. CI does not repeat that check.
"""

from __future__ import annotations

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
from maszynownia.trace.gates import uncovered_scenarios
from maszynownia.trace.ids import check_ids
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


def _author_model(value: str) -> str | None:
    """The one model an `Autorka:` value names: its `<provider>/<model>` word, else its only word; None for more."""
    words = _words(value)
    named = [word for word in words if "/" in word] or (words if len(words) == 1 else [])
    return _model(named[0]) if len(named) == 1 and "<" not in named[0] else None


def author_problem(repo: Repo, change: str, kto: str) -> str | None:
    """Why `kto` may not accept the change: no readable `Autorka:` line, or `kto` names the author's model."""
    models = [_author_model(value) for value in _author_lines(repo, change)]
    if not models or None in models:
        return (
            "no readable `Autorka: <provider>/<model>` line in stan.md or proposal.md (one model per line), "
            "so it cannot be told whether the author accepts her own change"
        )
    same = sorted({_model(word) for word in _words(kto)} & set(models))
    if same:
        return f"--kto names the author's model {same[0]!r}: another model than the author's reviews the change"
    return None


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
    if not kto.strip():
        raise AcceptanceError("--kto must not be empty")
    if not dowod.strip():
        raise AcceptanceError("--dowod must not be empty: note the result of the review (or the owner's answer)")
    entries = _load(repo, change)
    if problem := author_problem(repo, change, kto):
        raise AcceptanceError(problem)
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
