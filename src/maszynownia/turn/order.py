"""The order of one agent turn: who works, where, with what, within which budget (ADR 0008).

`masz tura start` writes it to `.masz/tmp/tura.json` together with the base HEAD; `masz tura zamknij` reads it.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from maszynownia.common import matches

TURN_PATH = ".masz/tmp/tura.json"

# Agent role -> may it change files. Names match the plugin's agents/*.md.
ROLES = {
    "analityczka": True,
    "wykonawczyni": True,
    "weryfikatorka-zgodnosci": False,
    "recenzentka-jakosci": False,
    "inwentaryzatorka": False,
}

# Accepted artifacts of a change (ADR 0006, U5) are outside every turn's scope, whatever the globs say;
# `**/` also covers the archive. tasks.md stays with the globs: ticking a box keeps its checksum.
PROTECTED = (
    "openspec/changes/**/proposal.md",
    "openspec/changes/**/design.md",
    "openspec/changes/**/specs/**",
    "openspec/changes/**/akceptacja.yaml",
    "openspec/changes/**/werdykt-*.md",
)
# The analyst writes the proposal and the deltas before anyone accepts them, so only the acceptance file, the
# reviewers' verdicts and the archive are outside her scope; once accepted, hook H2 and U5 guard those files.
ANALYST_PROTECTED = (
    "openspec/changes/**/akceptacja.yaml",
    "openspec/changes/**/werdykt-*.md",
    "openspec/changes/archive/**",
)


def is_protected(path: str, role: str) -> bool:
    """`path` is outside every turn of `role`; letter case is ignored (case-insensitive file systems)."""
    return matches(path.lower(), protected(role))


def protected(role: str) -> tuple[str, ...]:
    """Paths outside the scope of every turn of `role`, whatever its globs say."""
    return ANALYST_PROTECTED if role == "analityczka" else PROTECTED


class TurnError(Exception):
    """The turn cannot be started, read or closed; the message says what to do."""


@dataclass(frozen=True)
class Turn:
    """An open turn. `scope` empty = read-only. The budget is recorded, `masz` cannot enforce it."""

    role: str
    change: str
    branch: str
    head: str
    scope: tuple[str, ...]
    tools: tuple[str, ...]
    max_steps: int | None
    max_cost: str
    expected: str
    started: str

    @property
    def read_only(self) -> bool:
        return not self.scope


def save_turn(root: Path, turn: Turn) -> None:
    path = root / TURN_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(turn), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_turn(root: Path) -> Turn | None:
    """The open turn, None when there is none (TurnError when the file is broken)."""
    path = root / TURN_PATH
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        values = {field.name: raw[field.name] for field in fields(Turn)}
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise TurnError(f"{TURN_PATH} is unreadable ({exc!r}); drop it with `masz tura porzuc`") from exc
    values["scope"] = tuple(values["scope"])
    values["tools"] = tuple(values["tools"])
    return Turn(**values)


def drop_turn(root: Path) -> None:
    (root / TURN_PATH).unlink(missing_ok=True)
