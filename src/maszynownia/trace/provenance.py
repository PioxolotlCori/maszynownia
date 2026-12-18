"""N4 (ADR 0014): who may accept a change - an other-provider verdict at Z1/Z2, only the owner's answer at Z3.

The class is the `**Klasa**: Z1|Z2|Z3` line of `proposal.md`; the author is the `Autorka: <provider>/<model>` line of
`stan.md`. Both are needed only when the evidence is a verdict: an owner's answer accepts a change of any class, and
changes accepted by the owner before ADR 0014 stay valid without the new lines. A provider is a bare lowercase token;
known aliases and model families map to the provider that trains the model, so a gateway or an alias does not hide it.
"""

from __future__ import annotations

import re

from maszynownia.common import Repo
from maszynownia.trace.acceptance import AcceptanceError, change_dir
from maszynownia.trace.verdict import verdict_fields, verdict_file, verdict_problems

CLASSES = ("Z1", "Z2", "Z3")
OWNER_ONLY = "Z3"
PROPOSAL = "proposal.md"
STATE = "stan.md"
_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_CLASS_LINE = re.compile(r"^\*\*Klasa\*\*:(.*)$", re.IGNORECASE)
_AUTHOR_LINE = re.compile(r"^Autorka:(.*)$", re.IGNORECASE)
_TOKEN = re.compile(r"^[a-z0-9-]+$")
# Aliases of a provider and the model families it trains (the leading word of a model name).
_ALIASES = {"claude": "anthropic", "gemini": "google", "chatgpt": "openai", "gpt": "openai", "codex": "openai"}
_FAMILIES = {
    "claude": "anthropic",
    "gemini": "google",
    "gemma": "google",
    "gpt": "openai",
    "o1": "openai",
    "o3": "openai",
    "o4": "openai",
    "codex": "openai",
    "mistral": "mistral",
    "codestral": "mistral",
    "grok": "xai",
    "llama": "meta",
    "qwen": "alibaba",
    "deepseek": "deepseek",
}


def _bare(value: str) -> str:
    return value.strip().strip("`\"'").strip().lower()


def canonical(provider: str) -> str | None:
    """A provider as a bare lowercase token with aliases resolved; None when it is not a single token."""
    name = _bare(provider)
    if not _TOKEN.match(name):
        return None
    return _ALIASES.get(name, name)


def model_provider(model: str) -> str | None:
    """The provider behind a model name: `<provider>/<model>` prefix, else the model family; None when unknown."""
    segments = _bare(model).split("/")
    family = re.match(r"[a-z]+\d*", segments[-1])
    if family and family[0] in _FAMILIES:  # the model name itself is the most reliable sign
        return _FAMILIES[family[0]]
    for segment in segments[:-1]:  # `<provider>/<model>`, also behind a gateway: `<gateway>/<provider>/<model>`
        name = canonical(segment)
        if name is not None and name in _FAMILIES.values():
            return name
    return canonical(segments[0]) if len(segments) > 1 else None


def author(value: str) -> tuple[str, str] | None:
    """`<provider>/<model>` as (canonical provider, model), backticks and quotes stripped; None when malformed."""
    name, slash, model = _bare(value).partition("/")
    provider = canonical(name)
    if not slash or provider is None or not model or "/" in model or " " in model or "<" in model:
        return None
    return provider, model


def _lines(repo: Repo, path: str, pattern: re.Pattern[str]) -> list[str]:
    """Values of every line starting like `pattern` outside fenced code (duplicates are visible, trailing text too)."""
    if path not in repo.files:
        return []
    found, fenced = [], False
    for line in repo.read(path).splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (match := pattern.match(line)):
            found.append(match[1])
    return found


def change_class(repo: Repo, change: str) -> str | None:
    """Z1, Z2 or Z3 from the single `**Klasa**:` line of proposal.md; None when missing, repeated or not exact."""
    found = _lines(repo, change_dir(change) + PROPOSAL, _CLASS_LINE)
    klass = found[0].strip().upper() if len(found) == 1 else None
    return klass if klass in CLASSES else None


def change_author(repo: Repo, change: str) -> tuple[str, str] | None:
    """The author from the single `Autorka:` line of stan.md; None when missing, repeated or not provider/model."""
    found = _lines(repo, change_dir(change) + STATE, _AUTHOR_LINE)
    return author(found[0]) if len(found) == 1 else None


def _reviewer_problems(fields: dict[str, str], writer: tuple[str, str] | None) -> list[str]:
    reviewer = canonical(fields.get("dostawca", ""))
    if reviewer is None:
        return ["`dostawca` of the verdict must be one bare provider name (e.g. google)"]
    problems = []
    behind = model_provider(fields.get("model", ""))
    if behind is not None and behind != reviewer:
        problems.append(f"the verdict's model belongs to {behind!r}, not to `dostawca` {reviewer!r}")
    if writer is not None and writer[0] in (reviewer, behind):
        problems.append(f"the reviewer's provider {writer[0]!r} is the author's: needs another provider (ADR 0014)")
    claimed = author(fields.get("autorka", ""))
    if writer is not None and claimed != writer:
        problems.append(f"the verdict reviews author {fields.get('autorka', '')!r}, {STATE} names {'/'.join(writer)!r}")
    return problems


def verdict_provenance(repo: Repo, change: str, stage: str) -> list[str]:
    """Why the verdict of this stage cannot accept the change: Z3, unknown class or author, the author's provider."""
    problems = []
    klass = change_class(repo, change)
    if klass is None:
        problems.append(f"{PROPOSAL} has no single `**Klasa**: Z1|Z2|Z3` line, so a verdict cannot be checked")
    elif klass == OWNER_ONLY:
        problems.append("class Z3 is accepted only by the owner's answer, not by a verdict (ADR 0014)")
    writer = change_author(repo, change)
    if writer is None:
        problems.append(f"{STATE} has no single `Autorka: <provider>/<model>` line, so the reviewer cannot be checked")
    path = change_dir(change) + verdict_file(stage)
    if path not in repo.files:
        return [*problems, f"{verdict_file(stage)} is gone"]
    try:
        return problems + _reviewer_problems(verdict_fields(repo, path), writer)
    except AcceptanceError as exc:
        return [*problems, str(exc)]


def verdict_entry_problems(repo: Repo, change: str, stage: str, dowod: str) -> list[str]:
    """Everything `masz akceptuj` checks for a verdict, again: decision, sums, stage, file, provenance (U5, stan)."""
    try:
        problems = verdict_problems(repo, change, stage, dowod)
    except AcceptanceError as exc:
        problems = [str(exc)]
    return problems + verdict_provenance(repo, change, stage)
