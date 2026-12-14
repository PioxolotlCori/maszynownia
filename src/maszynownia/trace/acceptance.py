"""`akceptacja.yaml`: who accepted the spec and the plan of a change, and checksums of what they accepted (ADR 0006).

The file is a fixed YAML subset written by `masz akceptuj` (keys at indent 0/2/4, values as JSON strings), so it is
read without a YAML library (ADR 0003).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from maszynownia.common import Repo
from maszynownia.trace.specs import CHANGES_DIR

ACCEPTANCE = "akceptacja.yaml"
STAGES = ("spec", "plan")
FIELDS = ("kto", "kiedy", "dowod")
_TICKED = re.compile(r"^([ \t]*[-*][ \t]+)\[[xX]\]", re.MULTILINE)
_LINE = re.compile(r'^( *)("[^"]*"|[\w./-]+):(?: (.*))?$')
_STAGE_INDENT, _FIELD_INDENT, _SUM_INDENT = 0, 2, 4
_HEADER = (
    "# Written by `masz akceptuj` (ADR 0006). Do not edit: `masz check` (U5) compares the checksums with the files.\n"
)


class AcceptanceError(Exception):
    """akceptacja.yaml cannot be read."""


@dataclass
class Entry:
    kto: str
    kiedy: str
    dowod: str
    sha256: dict[str, str] = field(default_factory=dict)


def change_dir(change: str) -> str:
    return f"{CHANGES_DIR}{change}/"


def stage_of(name: str) -> str | None:
    """Which acceptance covers a file of a change (name relative to the change directory)."""
    if name == "proposal.md" or (name.startswith("specs/") and name.endswith("/spec.md")):
        return "spec"
    if name in ("design.md", "tasks.md"):
        return "plan"
    return None


def checksum(name: str, text: str) -> str:
    """sha256 of the file; line endings unified and, in tasks.md, ticked boxes count as open (ticking is progress)."""
    text = text.replace("\r\n", "\n")
    if name == "tasks.md":
        text = _TICKED.sub(r"\1[ ]", text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def current_sums(repo: Repo, change: str, stage: str) -> dict[str, str]:
    """Checksums of the files the given acceptance covers, as they are now."""
    prefix = change_dir(change)
    sums = {}
    for path in repo.files:
        name = path.removeprefix(prefix)
        if path.startswith(prefix) and stage_of(name) == stage:
            sums[name] = checksum(name, repo.read(path))
    return sums


def _value(raw: str, number: int) -> str:
    try:
        value = json.loads(raw) if raw.startswith('"') else raw
    except json.JSONDecodeError as exc:
        raise AcceptanceError(f"line {number}: bad string: {exc}") from exc
    return str(value)


def _entry(fields: dict[str, str], sums: dict[str, str], stage: str) -> Entry:
    missing = [key for key in FIELDS if not fields.get(key)]
    if missing or not sums:
        raise AcceptanceError(f"entry {stage!r} lacks {', '.join(missing) or 'sha256'}")
    return Entry(fields["kto"], fields["kiedy"], fields["dowod"], sums)


def parse_acceptance(text: str) -> dict[str, Entry]:
    """Parse the fixed subset; anything else raises AcceptanceError."""
    raw: dict[str, tuple[dict[str, str], dict[str, str]]] = {}
    stage: str | None = None
    in_sums = False
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _LINE.match(line)
        if match is None:
            raise AcceptanceError(f"line {number}: expected `key: value`")
        indent, key, value = len(match.group(1)), _value(match.group(2), number), match.group(3)
        if indent == _STAGE_INDENT and key in STAGES and not value and key not in raw:
            stage, in_sums = key, False
            raw[stage] = ({}, {})
        elif indent == _FIELD_INDENT and stage is not None and key in FIELDS and value:
            raw[stage][0][key] = _value(value, number)
        elif indent == _FIELD_INDENT and stage is not None and key == "sha256" and not value:
            in_sums = True
        elif indent == _SUM_INDENT and stage is not None and in_sums and value:
            raw[stage][1][key] = _value(value, number)
        else:
            raise AcceptanceError(f"line {number}: unexpected {line.strip()!r}")
    return {name: _entry(fields, sums, name) for name, (fields, sums) in raw.items()}


def render_acceptance(entries: dict[str, Entry]) -> str:
    lines = [_HEADER]
    for stage in STAGES:
        entry = entries.get(stage)
        if entry is None:
            continue
        lines.append(f"{stage}:\n")
        lines.extend(f"  {key}: {json.dumps(getattr(entry, key), ensure_ascii=False)}\n" for key in FIELDS)
        lines.append("  sha256:\n")
        lines.extend(f"    {json.dumps(name)}: {json.dumps(digest)}\n" for name, digest in sorted(entry.sha256.items()))
    return "".join(lines)


def read_acceptance(repo: Repo, change: str) -> dict[str, Entry] | None:
    """Entries of a change, None when it has no akceptacja.yaml (AcceptanceError when it is broken)."""
    path = change_dir(change) + ACCEPTANCE
    if path not in repo.files:
        return None
    return parse_acceptance(repo.read(path))


def drift(accepted: dict[str, str], current: dict[str, str]) -> list[str]:
    """Human-readable differences between accepted and current checksums (empty = unchanged)."""
    problems = []
    for name in sorted(set(accepted) | set(current)):
        if name not in current:
            problems.append(f"{name} removed after acceptance")
        elif name not in accepted:
            problems.append(f"{name} added after acceptance")
        elif accepted[name] != current[name]:
            problems.append(f"{name} changed after acceptance")
    return problems


def active_changes(repo: Repo) -> list[str]:
    """IDs of the changes under openspec/changes/ (archive excluded)."""
    changes = set()
    for path in repo.files:
        rest = path.removeprefix(CHANGES_DIR)
        if path.startswith(CHANGES_DIR) and "/" in rest and not rest.startswith("archive/"):
            changes.add(rest.split("/", 1)[0])
    return sorted(changes)
