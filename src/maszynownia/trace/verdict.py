"""`werdykt-<stage>.md`: an other-provider reviewer's verdict on the spec or plan of a change (ADR 0014).

The orchestrator writes the file outside the stage session from the reviewer's structured answer (the reviewer only
reads) using templates/change/werdykt.md; `masz akceptuj --dowod werdykt-<stage>.md` accepts the stage only when the
verdict accepts (decision ACCEPTED below) and its checksums match the files the acceptance covers now. Whether the
reviewer's provider differs from the author's is checked by U5 later (ADR 0014, N4), not here.
"""

from __future__ import annotations

import re

from maszynownia.common import Repo
from maszynownia.trace.acceptance import change_dir, current_sums

ACCEPTED = "PRZYJMUJ\u0118"  # Polish "I accept": the reviewer's decision word in the verdict file
FIELDS = ("dostawca", "model", "data", "autorka", "decyzja")
_FIELD = re.compile(r"^- (\w+): *(.*?) *$", re.MULTILINE)
_SUM_ROW = re.compile(r"^\| *`?([^|`]+?)`? *\| *`?([0-9a-f]{64})`? *\|", re.MULTILINE)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def verdict_file(stage: str) -> str:
    return f"werdykt-{stage}.md"


def is_verdict(name: str) -> bool:
    """A verdict file of a change (name relative to the change directory)."""
    return name in (verdict_file("spec"), verdict_file("plan"))


def names_verdict(dowod: str) -> bool:
    """The evidence points at a verdict file instead of the owner's message."""
    return dowod.strip().startswith("werdykt-")


def _fields(text: str) -> dict[str, str]:
    return {key: value for key, value in _FIELD.findall(text) if key in FIELDS}


def _field_problems(fields: dict[str, str]) -> list[str]:
    problems = [f"no `- {key}:` line" for key in FIELDS if not fields.get(key)]
    if fields.get("data") and not _DATE.match(fields["data"]):
        problems.append("`data` is not YYYY-MM-DD")
    if fields.get("autorka") and "/" not in fields["autorka"]:
        problems.append("`autorka` is not <provider>/<model>")
    if fields.get("decyzja") and fields["decyzja"] != ACCEPTED:
        problems.append(f"decision is {fields['decyzja']!r}, not {ACCEPTED}")
    return problems


def _sum_problems(listed: dict[str, str], now: dict[str, str]) -> list[str]:
    problems = [f"{name}: not reviewed (no checksum in the verdict)" for name in sorted(set(now) - set(listed))]
    problems += [f"{name}: reviewed but gone" for name in sorted(set(listed) - set(now))]
    problems += [
        f"{name}: changed after the review" for name in sorted(set(now) & set(listed)) if now[name] != listed[name]
    ]
    return problems


def verdict_problems(repo: Repo, change: str, stage: str, dowod: str) -> list[str]:
    """Why `dowod` is not a valid verdict for this stage; empty when the verdict accepts the current files."""
    expected = verdict_file(stage)
    if dowod.strip() != expected:
        return [f"--dowod must name {expected} for --etap {stage}"]
    path = repo.root / (change_dir(change) + expected)
    if not path.is_file():
        return [f"{change_dir(change)}{expected} does not exist"]
    text = path.read_text(encoding="utf-8")
    listed = {name.strip(): digest for name, digest in _SUM_ROW.findall(text)}
    problems = _field_problems(_fields(text))
    problems += _sum_problems(listed, current_sums(repo, change, stage))
    return [f"{expected}: {problem}" for problem in problems]
