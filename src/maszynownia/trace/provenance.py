"""N4 (ADR 0014, 0017): who may accept a change - an other-provider verdict, at Z3 together with a security review.

The class is the `**Klasa**: Z1|Z2|Z3` line of `proposal.md`; the author is the `Autorka: <provider>/<model>` line of
`stan.md`. Both are needed only when the evidence is a verdict: an owner's answer accepts a change of any class (still
required for customer production, which `masz` cannot tell from the files), and changes accepted by the owner before
ADR 0014 stay valid without the new lines. A verdict on a Z3 change must also carry a security review (ADR 0017,
`security_problems` in trace/verdict.py). A provider is one of PROVIDERS (aliases resolved); gateways and tools are
refused, and on both sides the model's family must belong to the declared provider, so neither an alias, a gateway
nor a tool name hides that the reviewer and the author share a provider.

A substitute review (ADR 0015: `niezaleznosc: zastepcza` after a failed attempt at another provider) may share the
author's provider, but needs another model than the author's and the change listed in BACKLOG until another provider
reviews it later. It never accepts a Z3 change: that one waits for another provider (ADR 0017).
"""

from __future__ import annotations

import re

from maszynownia.common import Repo
from maszynownia.trace.acceptance import AcceptanceError, change_dir
from maszynownia.trace.verdict import (
    INDEPENDENCE,
    SUBSTITUTE,
    parse_verdict,
    security_problems,
    unfenced,
    verdict_file,
    verdict_problems,
)

CLASSES = ("Z1", "Z2", "Z3")
SECURITY_REVIEWED = "Z3"  # a verdict accepts this class only with a security review in it (ADR 0017)
PROPOSAL = "proposal.md"
STATE = "stan.md"
BACKLOG = ".masz/zalegle-recenzje.md"  # changes accepted on a substitute review, until another provider reviews them
# an ID is one name, optionally one `archive/` segment (the ID of an archived change, ADR 0015 pt 3): no deeper path
_BACKLOG_LINE = re.compile(r"^- +`?((?:archive/)?[a-z0-9][a-z0-9-]*)`?(?::|\s|$)")
_ARCHIVE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}-(?=[a-z0-9])")
_H2 = re.compile(r"^ {0,3}##(?:[ \t]|$)")
_DOT = r"(?:(?<=[0-9])\.[0-9]+)*"  # dots only between digits
_MODEL_NAME = re.compile(rf"^[a-z][a-z0-9]*{_DOT}(?:-[a-z0-9]+{_DOT})*$")
# Words that name no model line: brands before the line's name (`claude-opus-*`) and release tags.
_NOT_A_LINE = frozenset(
    ("claude", "gemini", "gpt", "grok", "llama", "qwen", "deepseek", "mistral", "latest", "preview")
)
_CLASS_LINE = re.compile(r"^\*\*Klasa\*\*:(.*)$", re.IGNORECASE)
_AUTHOR_LINE = re.compile(r"^Autorka:(.*)$", re.IGNORECASE)
_TOKEN = re.compile(r"^[a-z0-9-]+$")
# Providers that train models (closed list: an unknown name is an error, never "another provider"), their aliases,
# and tools or gateways that run other providers' models and are therefore never a provider themselves.
PROVIDERS = ("anthropic", "google", "openai", "xai", "meta", "mistral", "deepseek", "alibaba")
_ALIASES = {
    "claude": "anthropic",
    "gemini": "google",
    "deepmind": "google",
    "google-deepmind": "google",
    "chatgpt": "openai",
    "gpt": "openai",
    "codex": "openai",
    "x-ai": "xai",
    "grok": "xai",
    "meta-llama": "meta",
    "llama": "meta",
    "mistralai": "mistral",
    "qwen": "alibaba",
}
GATEWAYS = (
    "openrouter",
    "opencode",
    "bedrock",
    "aws",
    "vertex",
    "vertexai",
    "azure",
    "litellm",
    "claude-code",
    "agy",
    "antigravity",
    "together",
    "fireworks",
    "groq",
    "ollama",
    "copilot",
    "cursor",
)
# The leading word of a model name (or of a segment of a vendor id like `us.anthropic.claude-...:0`) -> provider.
_FAMILIES = {
    "claude": "anthropic",
    "opus": "anthropic",
    "sonnet": "anthropic",
    "haiku": "anthropic",
    "gemini": "google",
    "gemma": "google",
    "gpt": "openai",
    "chatgpt": "openai",
    "codex": "openai",
    "o1": "openai",
    "o3": "openai",
    "o4": "openai",
    "grok": "xai",
    "llama": "meta",
    "mistral": "mistral",
    "mixtral": "mistral",
    "codestral": "mistral",
    "devstral": "mistral",
    "magistral": "mistral",
    "deepseek": "deepseek",
    "qwen": "alibaba",
    "qwq": "alibaba",
}
_SEGMENTS = re.compile(r"[/.:]")


def _bare(value: str) -> str:
    return value.strip().strip("`\"'").strip().lower()


def provider_problem(value: str) -> tuple[str | None, str | None]:
    """(provider, None) for a known provider or alias; (None, why) for anything else."""
    name = _bare(value)
    if not _TOKEN.match(name):
        return None, f"{value!r} is not one bare provider name"
    if name in GATEWAYS:
        return None, f"{name!r} is a tool or gateway, not a provider: name the model's provider"
    name = _ALIASES.get(name, name)
    if name not in PROVIDERS:
        return None, f"{name!r} is not a known provider ({', '.join(PROVIDERS)})"
    return name, None


def canonical(value: str) -> str | None:
    """A known provider from a name or alias; None otherwise."""
    return provider_problem(value)[0]


def model_provider(model: str) -> str | None:
    """The provider behind a model name from its family or a provider segment; None when unknown."""
    for segment in reversed(_SEGMENTS.split(_bare(model))):  # the model name itself is the most reliable sign
        word = re.match(r"[a-z]+", segment)
        with_digits = re.match(r"[a-z]+\d+", segment)
        for key in (with_digits[0] if with_digits else None, word[0] if word else None):
            if key in _FAMILIES:
                return _FAMILIES[key]
        if canonical(segment):
            return canonical(segment)
    return None


def _side_problems(who: str, provider: str, model: str) -> tuple[set[str], list[str]]:
    """Providers one side stands for (declared and the model's) and what is wrong with them."""
    known, problem = provider_problem(provider)
    if problem:
        return set(), [f"{who}: {problem}"]
    name = _bare(model)
    if not name or any(char.isspace() for char in name):
        return {str(known)}, [f"{who}: model {model!r} must be one name without spaces"]
    behind = model_provider(model)
    if behind is not None and behind != known:
        return {str(known), behind}, [f"{who}: model {model!r} belongs to {behind!r}, not to {known!r}"]
    return {str(known)}, []


def author(value: str) -> tuple[str, str] | None:
    """`<provider>/<model>` as (provider as written, lowercase; model); None when not in that form."""
    name, slash, model = _bare(value).partition("/")
    if not slash or not _TOKEN.match(name) or not model or "/" in model or " " in model or "<" in model:
        return None
    return name, model


def _lines(repo: Repo, path: str, pattern: re.Pattern[str]) -> list[str]:
    """Values of every line starting like `pattern` outside fenced code (duplicates are visible, trailing text too)."""
    if path not in repo.files:
        return []
    return [match[1] for line in unfenced(repo.read(path)) if (match := pattern.match(line))]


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
    reviewers, problems = _side_problems(
        "the verdict's `dostawca`", fields.get("dostawca", ""), fields.get("model", "")
    )
    if writer is None:
        return problems
    writers, author_problems = _side_problems(f"{STATE} author", *writer)
    problems += author_problems
    shared = sorted(reviewers & writers)
    if shared and fields.get(INDEPENDENCE) != SUBSTITUTE:
        problems.append(f"the reviewer's provider {shared[0]!r} is the author's: needs another provider (ADR 0014)")
    elif shared and (problem := _substitute_model_problem(fields.get("model", ""), writer[1])):
        problems.append(problem)
    if author(fields.get("autorka", "")) != writer:
        problems.append(f"the verdict reviews author {fields.get('autorka', '')!r}, {STATE} names {'/'.join(writer)!r}")
    return problems


def backlog(repo: Repo) -> set[str]:
    """Open entries of BACKLOG: `- <id>` lines before the first `## ` heading, outside code and HTML comments.

    A reviewed entry is removed from the file, so nothing below a later section (e.g. a "done" list) counts.
    """
    if BACKLOG not in repo.files:
        return set()
    found: set[str] = set()
    for line in unfenced(repo.read(BACKLOG), comments=True):
        if _H2.match(line):
            break
        if match := _BACKLOG_LINE.match(line):
            found.add(match[1])
    return found


def _family(name: str) -> str | None:
    """The provider of a model from its first word only (`claude-...`, `opus-...`, `o3-...`), never a later segment."""
    word = re.match(r"[a-z]+", name)
    with_digits = re.match(r"[a-z]+\d+", name)
    for key in (with_digits[0] if with_digits else None, word[0] if word else None):
        if key in _FAMILIES:
            return _FAMILIES[key]
    return None


def _line_words(model: str) -> set[str]:
    """The words naming the model's line (`opus`, `sonnet`, `neon`): letters only, two or more, no brand or tag."""
    return set(re.findall(r"[a-z]{2,}", _bare(model))) - _NOT_A_LINE


def _substitute_model_problem(reviewer: str, writer: str) -> str | None:
    """A substitute reviewer names one bare model of a known family from another line than the author's model.

    Another version of the same line (`opus-4` for an `opus-5` author) is not another model; a name without a line
    word (`claude`, `gpt-5`) cannot be told apart, so it is refused.
    """
    name = _bare(reviewer)
    if not _MODEL_NAME.match(name) or _family(name) is None:
        return f"a {SUBSTITUTE} review names one bare model of a known family, not {reviewer!r} (ADR 0015)"
    mine, theirs = _line_words(name), _line_words(writer)
    if not mine or not theirs or mine & theirs:
        return f"a {SUBSTITUTE} review needs a model of another line than the author's {writer!r} (ADR 0015)"
    return None


def _backlog_names(change: str) -> set[str]:
    """The names a backlog line may use for a change: its ID, and for an archived one also the name it had before.

    `openspec archive` moves `<name>` to `archive/<date>-<name>`; the line written before closing (`- <name>`) must
    still match, or U6 (archive before merging) and U5 (line in the backlog) contradict each other (ADR 0015 pt 3).
    """
    if not change.startswith("archive/"):
        return {change}
    bare = change.removeprefix("archive/")
    return {change, bare, _ARCHIVE_DATE.sub("", bare, count=1)}


def _backlog_problems(repo: Repo, change: str, fields: dict[str, str]) -> list[str]:
    if fields.get(INDEPENDENCE) != SUBSTITUTE or _backlog_names(change) & backlog(repo):
        return []
    return [f"a {SUBSTITUTE} review needs the line `- {change}` in {BACKLOG} until another provider reviews it"]


def _z3_independence(fields: dict[str, str]) -> list[str]:
    """A substitute review never accepts Z3: the change waits for another provider (ADR 0017)."""
    if fields.get(INDEPENDENCE) != SUBSTITUTE:
        return []
    return [
        f"class Z3 needs another provider's security review; a {SUBSTITUTE} review never accepts it, the change "
        "waits for another provider (ADR 0017)"
    ]


def verdict_provenance(repo: Repo, change: str, stage: str) -> list[str]:
    """Why this stage's verdict cannot accept the change: class, author, provider, Z3 without a security review."""
    problems = []
    klass = change_class(repo, change)
    if klass is None:
        problems.append(f"{PROPOSAL} has no single `**Klasa**: Z1|Z2|Z3` line, so a verdict cannot be checked")
    writer = change_author(repo, change)
    if writer is None:
        problems.append(f"{STATE} has no single `Autorka: <provider>/<model>` line, so the reviewer cannot be checked")
    path = change_dir(change) + verdict_file(stage)
    if path not in repo.files:
        return [*problems, f"{verdict_file(stage)} is gone"]
    try:
        parsed = parse_verdict(repo, path)
        if klass == SECURITY_REVIEWED:
            problems += security_problems(parsed) + _z3_independence(parsed[0])
        return problems + _reviewer_problems(parsed[0], writer) + _backlog_problems(repo, change, parsed[0])
    except AcceptanceError as exc:
        return [*problems, str(exc)]


def verdict_entry_problems(repo: Repo, change: str, stage: str, dowod: str) -> list[str]:
    """Everything `masz akceptuj` checks for a verdict, again: decision, sums, stage, file, provenance (U5, stan)."""
    try:
        problems = verdict_problems(repo, change, stage, dowod)
    except AcceptanceError as exc:
        problems = [str(exc)]
    return problems + verdict_provenance(repo, change, stage)
