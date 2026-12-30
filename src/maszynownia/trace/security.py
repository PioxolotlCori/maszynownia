"""A change of the highest risk class needs a security review, and the note says its result (ADR 0021).

`masz akceptuj` and `masz zamknij` ask for it; CI does not repeat it, so earlier acceptances stay valid.
"""

from __future__ import annotations

import re
import unicodedata

from maszynownia.common import Repo
from maszynownia.trace.acceptance import change_dir
from maszynownia.trace.owner import TEMPLATE
from maszynownia.trace.small import prose

# Polish words of the file format, escaped because code is English.
SECURITY = "bezpiecze\u0144stwo"
_CLASS = re.compile(r"^\W*klasa(?: zmiany)?\W*?:(.*)$", re.IGNORECASE)
_VALUE = re.compile(r"^\W*(Z\d)\b", re.IGNORECASE)
_EMPTY = r"(?:nic|brak|ok|nie dotyczy|nie|n/a)"
_NOTE = re.compile(rf"\b{SECURITY}:\s*+(?!{_EMPTY}\W*(?:[;.,]|$))[^;]*\w", re.IGNORECASE)


def _classes(lines: list[str]) -> list[str]:
    """The class each class line names, empty when it names none."""
    found = [match[1] for line in lines if (match := _CLASS.match(line))]
    return [match[1].upper() if (match := _VALUE.match(value)) else "" for value in found]


def _low_risk(repo: Repo, change: str) -> bool:
    """proposal.md says Z1 or Z2 and nothing else, in prose; in doubt the class is the highest (ADR 0014)."""
    path = change_dir(change) + "proposal.md"
    if path not in repo.files:
        return False
    text = repo.read(path)
    return bool(_classes(prose(text))) and set(_classes(text.splitlines())) <= {"Z1", "Z2"}


def security_problem(repo: Repo, change: str, note: str) -> str | None:
    """Why the note is not enough for this change: Z3 (or no readable class) without the security review."""
    note = " ".join(unicodedata.normalize("NFC", note).split())
    if _low_risk(repo, change) or (_NOTE.search(note) and not TEMPLATE.search(note)):
        return None
    return (
        f"a Z3 change needs a security review: add `{SECURITY}: <what was checked and the result>` to the note "
        "(proposal.md says Z3, or has no readable `**Klasa**: Z1` or `**Klasa**: Z2` line)"
    )
