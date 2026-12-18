"""N4 (ADR 0014): who may accept a change - an other-provider verdict at Z1/Z2, only the owner's answer at Z3.

The class is the `**Klasa**: Z1|Z2|Z3` line of `proposal.md`; the author is the `Autorka: <provider>/<model>` line of
`stan.md`. Both are needed only when the evidence is a verdict: an owner's answer accepts a change of any class, and
changes accepted by the owner before ADR 0014 stay valid without the new lines.
"""

from __future__ import annotations

import re

from maszynownia.common import Repo
from maszynownia.trace.acceptance import AcceptanceError, change_dir
from maszynownia.trace.verdict import verdict_fields, verdict_file

CLASSES = ("Z1", "Z2", "Z3")
OWNER_ONLY = "Z3"
PROPOSAL = "proposal.md"
STATE = "stan.md"
_CLASS = re.compile(r"^\*\*Klasa\*\*:[ \t]*(\S+)[ \t]*$", re.MULTILINE | re.IGNORECASE)
_AUTHOR = re.compile(r"^Autorka:[ \t]*`?([^`\s]+)`?[ \t]*$", re.MULTILINE | re.IGNORECASE)


def provider(value: str) -> str | None:
    """The provider part of `<provider>/<model>`, normalized; None when the value is not in that form."""
    name, slash, model = value.strip().partition("/")
    name = name.strip().lower()
    if not slash or not name or not model.strip() or "<" in value:
        return None
    return name


def change_class(repo: Repo, change: str) -> str | None:
    """Z1, Z2 or Z3 from the single `**Klasa**:` line of proposal.md; None when missing, repeated or unknown."""
    path = change_dir(change) + PROPOSAL
    found = _CLASS.findall(repo.read(path)) if path in repo.files else []
    if len(found) != 1 or found[0].upper() not in CLASSES:
        return None
    return str(found[0]).upper()


def author_provider(repo: Repo, change: str) -> str | None:
    """The author's provider from the single `Autorka:` line of stan.md; None when missing or not provider/model."""
    path = change_dir(change) + STATE
    found = _AUTHOR.findall(repo.read(path)) if path in repo.files else []
    return provider(found[0]) if len(found) == 1 else None


def verdict_provenance(repo: Repo, change: str, stage: str) -> list[str]:
    """Why the verdict of this stage cannot accept the change: Z3, unknown class or author, the same provider."""
    problems = []
    klass = change_class(repo, change)
    if klass is None:
        problems.append(f"{PROPOSAL} has no single `**Klasa**: Z1|Z2|Z3` line, so a verdict cannot be checked")
    elif klass == OWNER_ONLY:
        problems.append("class Z3 is accepted only by the owner's answer, not by a verdict (ADR 0014)")
    author = author_provider(repo, change)
    if author is None:
        problems.append(f"{STATE} has no single `Autorka: <provider>/<model>` line, so the reviewer cannot be checked")
    path = change_dir(change) + verdict_file(stage)
    if path not in repo.files:
        return [*problems, f"{verdict_file(stage)} is gone"]
    try:
        fields = verdict_fields(repo, path)
    except AcceptanceError as exc:
        return [*problems, str(exc)]
    reviewer, claimed = fields.get("dostawca", "").strip().lower(), provider(fields.get("autorka", ""))
    if author is not None and reviewer == author:
        problems.append(f"the reviewer's provider {reviewer!r} is the author's: needs another provider (ADR 0014)")
    if author is not None and claimed != author:
        problems.append(f"the verdict names author provider {claimed!r}, {STATE} says {author!r}")
    return problems
