"""What the owner is asked and shown before a change is finished (ADR 0020): three lines of proposal.md.

`OWNER_LINE` says what the owner was asked before the build, `PREVIEW_LINE` after which task a change of the look is
shown, `SPLIT_LINE` why a big change is not split. `masz akceptuj` and `masz zamknij` read them; CI does not repeat it.
"""

from __future__ import annotations

import re

from maszynownia.common import Repo
from maszynownia.trace.acceptance import change_dir
from maszynownia.trace.small import prose
from maszynownia.trace.specs import load_specs

MAX_SCENARIOS = 30
# Polish words of the file format (ADR 0020), escaped because code is English.
OWNER_LINE = "**W\u0142a\u015bciciel**"
PREVIEW_LINE = "**Podgl\u0105d**"
SPLIT_LINE = "**Podzia\u0142**"
_ASKED = re.compile(r"zapytano \d{4}-\d{2}-\d{2}: \S.*")
_NOT_ASKED = re.compile(r"bez pyta\u0144: \S.*")
_PREVIEW = re.compile(r"po zadaniu (1\.\d+)")
_NO_PREVIEW = re.compile(r"nie dotyczy: \S.*")
_TASK = re.compile(r"^[ \t]*[-*][ \t]+\[[ xX]\][ \t]+(?:\*\*)?(\d+(?:\.\d+)*)\b")
_REVIEW = re.compile(
    r"\S.*?: znaleziono: (?:nic; sprawdzono: \S.*|(?!(?:nic|brak)\s*[;.,])\S.*; poprawiono: \S.*)", re.IGNORECASE
)
_SHOWN = re.compile(r"\d{4}-\d{2}-\d{2}: \S.*")
# Text left from a template or a command, not any `<...>`: a question may name a tag or compare numbers.
TEMPLATE = re.compile(r"<(?:RRRR-MM-DD|data|pytanie|gdzie|pow\u00f3d|notatka|dostawca|kto|co|n)\b[^>]*>", re.IGNORECASE)


def _values(repo: Repo, change: str, name: str) -> list[str]:
    """Values of the `<name>: ` lines of proposal.md outside code and comments; template text is no value."""
    path = change_dir(change) + "proposal.md"
    if path not in repo.files:
        return []
    start = name + ":"
    lines = (line.replace("<!>", "") for line in prose(repo.read(path)))
    found = [line[len(start) :].strip().strip("`").strip() for line in lines if line.startswith(start)]
    return ["" if TEMPLATE.search(value) else value for value in found]


def _one_of(repo: Repo, change: str, name: str, allowed: tuple[re.Pattern[str], ...], hint: str) -> list[str]:
    values = _values(repo, change, name)
    if len(values) == 1 and any(pattern.fullmatch(values[0]) for pattern in allowed):
        return []
    found = "no such line" if not values else "more than one" if len(values) > 1 else f"found {values[0]!r}"
    return [f"proposal.md needs exactly one line `{name}: ...` ({found}): {hint}"]


def spec_problems(repo: Repo, change: str) -> list[str]:
    """What is missing for the acceptance of the spec."""
    problems = _one_of(
        repo,
        change,
        OWNER_LINE,
        (_ASKED, _NOT_ASKED),
        "`zapytano <YYYY-MM-DD>: <question - answer>` or `bez pyta\u0144: <where the brief answers it>`",
    )
    problems += _one_of(
        repo,
        change,
        PREVIEW_LINE,
        (_PREVIEW, _NO_PREVIEW),
        "`po zadaniu 1.<n>` (a task of the first step) or `nie dotyczy: <why>`",
    )
    count = sum(len(req.scenarios) for doc in load_specs(repo) if doc.change == change for req in doc.requirements)
    if count > MAX_SCENARIOS and not any(_values(repo, change, SPLIT_LINE)):
        problems.append(
            f"{count} scenarios in the delta, over {MAX_SCENARIOS}: split the change, "
            f"or say in proposal.md why not (`{SPLIT_LINE}: <why>`)"
        )
    return problems


def preview_task(repo: Repo, change: str) -> str | None:
    """The task after which the owner sees the change, None when the proposal names none."""
    for value in _values(repo, change, PREVIEW_LINE):
        if match := _PREVIEW.fullmatch(value):
            return match[1]
    return None


def plan_problems(repo: Repo, change: str) -> list[str]:
    task, path = preview_task(repo, change), change_dir(change) + "tasks.md"
    if task is None or path not in repo.files:
        return []
    if task in [match[1] for line in prose(repo.read(path)) if (match := _TASK.match(line))]:
        return []
    return [f"the preview is due after task {task} (`{PREVIEW_LINE}` in proposal.md), but tasks.md has no such task"]


def review_problem(note: str) -> str | None:
    """Why the note on the review of the diff does not say what the review found."""
    if _REVIEW.fullmatch(note) and not TEMPLATE.search(note):
        return None
    return (
        '--recenzja is "<who>: znaleziono: <what>; poprawiono: <what>" '
        'or "<who>: znaleziono: nic; sprawdzono: <what>" (the review of the diff)'
    )


def reviewer(note: str) -> str:
    """Who reviewed the diff: what stands before the findings in a note that `review_problem` lets through."""
    return re.split(": znaleziono:", note, maxsplit=1, flags=re.IGNORECASE)[0]


def closing_note(repo: Repo, change: str, preview: str) -> tuple[str, str | None]:
    """The line on the preview for the review note, and why the change cannot be closed without it."""
    task, preview = preview_task(repo, change), " ".join(preview.split())
    if preview and _SHOWN.fullmatch(preview) and not TEMPLATE.search(preview):
        return f"{PREVIEW_LINE}: {preview}", None
    if task is None and not preview:
        return "", None
    why = f"the owner sees this change after task {task}; " if task else ""
    return "", why + 'say when it was shown and the answer: --podglad "<YYYY-MM-DD>: <answer>"'
