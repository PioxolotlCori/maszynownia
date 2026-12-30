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
_CLASS_LINE = re.compile(r"^[\W\d_]*klasa(?![^\W_])", re.IGNORECASE)
_LOW = re.compile(r"^[\W_]*klasa(?: zmiany)?[\W_]*?:[\W_]*Z[12](?![^\W_])", re.IGNORECASE)
_LABEL = re.compile(r"^[\W_]*klasa(?: zmiany)?[\W_]*?:", re.IGNORECASE)
_HIGHEST = re.compile(r"(?<![^\W_])Z3(?![^\W_])", re.IGNORECASE)
_NOTE = re.compile(rf"\b{SECURITY}:([^;]*)", re.IGNORECASE)
_PLACEHOLDER = re.compile(r"[^\w<]*<[^<>]*>")
_EMPTY = re.compile(
    r"(?:nic|nie|brak|ok|nie dotyczy|nie sprawdzono|none|todo|n/a|n\. ?d|nd)[\W_]*(?:[.,].*)?|\w?[\W_]*", re.IGNORECASE
)


def _why_highest(repo: Repo, change: str) -> str | None:
    """Why the change counts as Z3, None when proposal.md says Z1 or Z2; in doubt the class is the highest (ADR 0014).

    A class line is read from the raw text, so a Z3 in code or in a comment counts too; Z1 or Z2 only counts in prose.
    """
    path = change_dir(change) + "proposal.md"
    text = repo.read(path) if path in repo.files else ""
    for line in text.splitlines():
        if _CLASS_LINE.match(line) and _HIGHEST.search(line):
            return f"the class line {line.strip()!r} of proposal.md names Z3; if the class is lower, leave Z3 out of it"
        if _LABEL.match(line) and not _LOW.match(line):
            return f"the class line {line.strip()!r} of proposal.md names neither Z1 nor Z2"
    if any(_LOW.match(line) for line in prose(text)):
        return None
    return "proposal.md has no readable `**Klasa**: Z1` or `**Klasa**: Z2` line"


def _says_something(value: str) -> bool:
    if _PLACEHOLDER.match(value):
        return False
    return not _EMPTY.fullmatch(re.sub(r"^[\W_]+", "", value))


def security_problem(repo: Repo, change: str, note: str) -> str | None:
    """Why the note is not enough for this change: Z3 (or no readable class) without the security review."""
    why = _why_highest(repo, change)
    if why is None:
        return None
    note = " ".join(unicodedata.normalize("NFC", note).split())
    if any(_says_something(value) for value in _NOTE.findall(note)) and not TEMPLATE.search(note):
        return None
    return (
        f"a Z3 change needs a security review: add `{SECURITY}: <what was checked and the result>` to the note, "
        f"in your own words ({why})"
    )
