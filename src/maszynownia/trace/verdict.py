"""`werdykt-<stage>.md`: an other-provider reviewer's verdict on the spec or plan of a change (ADR 0014, 0017).

The orchestrator writes the file outside the stage session from the reviewer's structured answer (the reviewer only
reads) using templates/change/werdykt.md; `masz akceptuj --dowod werdykt-<stage>.md` accepts the stage only when the
verdict accepts (decision ACCEPTED below) and its checksums match the files the acceptance covers now. Whether the
reviewer's provider differs from the author's (N4) is checked by trace/provenance.py, in `masz akceptuj` and U5.
At class Z3 the verdict also carries a security review (ADR 0017): the field SECURITY with the decision ACCEPTED and
a SECURITY_SECTION section with at least one list item with text (`security_problems`).
"""

from __future__ import annotations

import re
import unicodedata

from maszynownia.common import Repo
from maszynownia.trace.acceptance import AcceptanceError, change_dir, current_sums

ACCEPTED = "PRZYJMUJ\u0118"  # Polish "I accept": the reviewer's decision word in the verdict file
FIELDS = ("dostawca", "model", "data", "autorka", "decyzja")
# Optional (ADR 0015): `niezaleznosc: zastepcza` marks a substitute review by the author's provider after a failed
# attempt at another provider, recorded in `proba: <YYYY-MM-DD> <tool>: <error>`.
INDEPENDENCE = "niezaleznosc"
ATTEMPT = "proba"
OTHER_PROVIDER = "inny-dostawca"
SUBSTITUTE = "zastepcza"
# Required at Z3, optional below (ADR 0017): the security review's decision, and the section with what it checked.
SECURITY = "bezpieczenstwo"
SECURITY_SECTION = "Bezpiecze\u0144stwo"  # Polish "Security"
OPTIONAL = (INDEPENDENCE, ATTEMPT, SECURITY)
SUMS_SECTION = "Sumy"
_FIELD = re.compile(r"^- (\w+): *(.*?) *$")
_SUM_ROW = re.compile(r"^\| *`?([^|`]+?)`? *\| *`?([0-9a-fA-F]{64})`? *\|")
_SECTION = re.compile(r"^## +(.+?) *$")
_MAX_INDENT = 3  # a fence line may be indented up to three spaces (CommonMark)
_COMMENT_OPEN = re.compile(r"^ {0,3}<!--")
_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_ATTEMPT = re.compile(r"^\d{4}-\d{2}-\d{2} +[^\s:]+: +\S")  # <YYYY-MM-DD> <tool>: <error>
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# A list item of the security section and what makes it empty: a thematic break (`- - -`), a task box, a comment.
_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d{1,9}[.)])[ \t]+(.*)$")
_BREAK = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_TASK_BOX = re.compile(r"^\[[ xX]\](?:[ \t]+|$)")
_MARKER = re.compile(r"^(?:[-*+]|\d{1,9}[.)])(?:[ \t]+|$)")  # a nested list marker at the start of an item's text
_INLINE_COMMENT = re.compile(r"<!--.*?(?:-->|$)")  # closed on the line, or open to its end


def verdict_file(stage: str) -> str:
    return f"werdykt-{stage}.md"


def is_verdict(name: str) -> bool:
    """A verdict file of a change (name relative to the change directory), in any letter case."""
    return name.lower() in (verdict_file("spec"), verdict_file("plan"))


def names_verdict(dowod: str) -> bool:
    """The evidence points at a verdict file instead of the owner's message."""
    return dowod.strip().lower().startswith("werdykt-")  # any letter case, like is_verdict


def _closes(line: str, fence: str) -> bool:
    return re.match(rf"^ {{0,{_MAX_INDENT}}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$", line) is not None


def unfenced(text: str, *, comments: bool = False) -> list[str]:
    """Lines outside fenced code blocks (and, with `comments`, outside HTML comment blocks), in one pass.

    Fences close as in CommonMark: the same character, at least as long, no info string; a backtick run followed by
    more backticks (an inline code span) opens nothing. A line starting with `<!--` opens an HTML block that ends
    with the line holding `-->` (or at the end of the text; a `<!--` after the last `-->` keeps it open); its lines
    are dropped whole, text after `-->` included.
    """
    kept: list[str] = []
    fence: str | None = None
    comment = False
    for line in text.splitlines():
        if comment:
            comment = "-->" not in line or line.rfind("<!--") > line.rfind("-->")
        elif fence is not None:
            fence = None if _closes(line, fence) else fence
        elif comments and _COMMENT_OPEN.match(line):
            comment = line.rfind("<!--") > line.rfind("-->")  # still open after the last close on the line
        elif (opening := _OPEN.match(line)) and not (opening[1][0] == "`" and "`" in opening[2]):
            fence = opening[1]
        else:
            kept.append(line)
    return kept


def _strip_comment(line: str, comment: bool) -> tuple[str, bool]:
    """The part of a line outside HTML comments, and whether a comment is still open after it."""
    kept = ""
    while line:
        if comment:
            end = line.find("-->")
            if end < 0:
                return kept, True
            line, comment = line[end + 3 :], False
        else:
            start = line.find("<!--")
            if start < 0:
                return kept + line, False
            kept, line, comment = kept + line[:start], line[start + 4 :], True
    return kept, comment


def _uncommented(text: str) -> str:
    """The text without HTML comments anywhere outside fenced code, also when `<!--` opens mid-line or spans lines.

    A comment must not hide or add a field, a section or a list item; a line left empty by a comment stays empty.
    """
    kept: list[str] = []
    fence: str | None = None
    comment = False
    for line in text.splitlines():
        if fence is not None:
            kept.append(line)
            fence = None if _closes(line, fence) else fence
            continue
        visible, comment = _strip_comment(line, comment)
        if (opening := _OPEN.match(visible)) and not (opening[1][0] == "`" and "`" in opening[2]):
            fence = opening[1]
        kept.append(visible)
    return "\n".join(kept)


def _sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Lines before the first `## ` heading (the header) and the lines of each `## ` section.

    HTML comments are removed first, then fenced code is skipped. A section heading that appears twice raises
    AcceptanceError: a second `## Sumy` must not add or replace rows.
    """
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current = header
    for line in unfenced(_uncommented(text)):
        if heading := _SECTION.match(line):
            if heading[1] in sections:
                raise AcceptanceError(f"duplicate section {heading[1]!r}")
            current = sections[heading[1]] = []
        else:
            current.append(line)
    return header, sections


def _unique(pairs: list[tuple[str, str]], what: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for key, value in pairs:
        if key in found:
            raise AcceptanceError(f"duplicate {what} {key!r}")
        found[key] = value
    return found


def _fold(name: str) -> str:
    """A field name without case and diacritics (the section name with Polish letters -> `bezpieczenstwo`)."""
    decomposed = unicodedata.normalize("NFKD", name.replace("\u0142", "l").replace("\u0141", "L"))
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()


def _fields(header: list[str]) -> dict[str, str]:
    """Fields from the header only: a `- decyzja:` line in the notes never overrides the decision.

    A field spelt like a known one but not exactly (case, diacritics) raises AcceptanceError instead of being ignored.
    """
    known = FIELDS + OPTIONAL
    pairs = []
    for line in header:
        if (match := _FIELD.match(line)) is None:
            continue
        if match[1] in known:
            pairs.append((match[1], match[2]))
        elif _fold(match[1]) in known:
            raise AcceptanceError(f"field {match[1]!r} must be spelt exactly {_fold(match[1])!r}")
    return _unique(pairs, "field")


def _sums(section: list[str]) -> dict[str, str]:
    """Checksums from the `## Sumy` table only, one row per file."""
    pairs = [(m[1].strip(), m[2].lower()) for line in section if (m := _SUM_ROW.match(line))]
    return _unique(pairs, "checksum row for")


def _field_problems(fields: dict[str, str]) -> list[str]:
    problems = [f"no `- {key}:` line before the first section" for key in FIELDS if not fields.get(key)]
    if fields.get("data") and not _DATE.match(fields["data"]):
        problems.append("`data` is not YYYY-MM-DD")
    provider, slash, model = fields.get("autorka", "").partition("/")
    if fields.get("autorka") and not (slash and provider.strip() and model.strip()):
        problems.append("`autorka` is not <provider>/<model>")
    if fields.get("decyzja") and fields["decyzja"] != ACCEPTED:
        problems.append(f"decision is {fields['decyzja']!r}, not {ACCEPTED}")
    independence = fields.get(INDEPENDENCE, OTHER_PROVIDER)
    if independence not in (OTHER_PROVIDER, SUBSTITUTE):
        problems.append(f"`{INDEPENDENCE}` is {independence!r}, not {OTHER_PROVIDER} or {SUBSTITUTE}")
    attempt = fields.get(ATTEMPT, "")
    if independence == SUBSTITUTE and not (_DATE.match(attempt[:10]) and _ATTEMPT.match(attempt)):
        problems.append(f"a {SUBSTITUTE} review needs `- {ATTEMPT}: <YYYY-MM-DD> <tool>: <error>` (ADR 0015)")
    if SECURITY in fields and fields[SECURITY] != ACCEPTED:
        problems.append(f"security review is {fields[SECURITY]!r}, not {ACCEPTED} (ADR 0017)")
    return problems


def _sum_problems(listed: dict[str, str], now: dict[str, str]) -> list[str]:
    problems = [f"{name}: not reviewed (no checksum in the verdict)" for name in sorted(set(now) - set(listed))]
    problems += [f"{name}: reviewed but gone" for name in sorted(set(listed) - set(now))]
    problems += [
        f"{name}: changed after the review" for name in sorted(set(now) & set(listed)) if now[name] != listed[name]
    ]
    return problems


def _read(repo: Repo, path: str) -> str:
    try:
        return (repo.root / path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise AcceptanceError(f"{path} cannot be read as UTF-8: {exc}") from exc


Parsed = tuple[dict[str, str], dict[str, list[str]]]  # header fields and the lines of each `## ` section


def parse_verdict(repo: Repo, path: str) -> Parsed:
    """Header fields and sections of a verdict file, read once (AcceptanceError when unreadable or repeated)."""
    try:
        header, sections = _sections(_read(repo, path))
        return _fields(header), sections
    except AcceptanceError as exc:
        raise AcceptanceError(f"{path}: {exc}") from exc


def _has_text(line: str) -> bool:
    """A list item whose text, without inline comments, nested markers and task boxes, has a letter or a digit."""
    item = _ITEM.match(line)
    if item is None or _BREAK.match(line):
        return False
    text, previous = _INLINE_COMMENT.sub("", item[1]).strip(), None
    while text != previous:  # nested markers and task boxes: `- - [x]`, `- 1.`
        previous = text
        text = _TASK_BOX.sub("", _MARKER.sub("", text).strip()).strip()
    return any(char.isalnum() for char in text)


def security_problems(parsed: Parsed) -> list[str]:
    """What a verdict on a Z3 change lacks for its security review (ADR 0017); empty when it has one.

    The header needs `- bezpieczenstwo:` with exactly the decision ACCEPTED, and the SECURITY_SECTION section at
    least one list item with text outside fenced code and HTML comments. Whether the items cover every Z3 trigger is
    judged by the review, not here.
    """
    fields, sections = parsed
    problems = []
    if SECURITY not in fields:
        problems.append(f"class Z3 needs a security review: `- {SECURITY}: {ACCEPTED}` before the first section")
    elif fields[SECURITY] != ACCEPTED:
        problems.append(f"class Z3 needs the security review's decision {ACCEPTED}, not {fields[SECURITY]!r}")
    if not any(_has_text(line) for line in sections.get(SECURITY_SECTION, [])):
        problems.append(f"class Z3 needs a `## {SECURITY_SECTION}` section with at least one list item with text")
    return [f"{problem} (ADR 0017)" for problem in problems]


def verdict_problems(repo: Repo, change: str, stage: str, dowod: str) -> list[str]:
    """Why `dowod` is not a valid verdict for this stage; empty when the verdict accepts the current files.

    A verdict that cannot be read (encoding, I/O) or has a duplicate field or checksum row raises AcceptanceError.
    """
    expected = verdict_file(stage)
    if dowod.strip() != expected:
        return [f"must name {expected} for --etap {stage}"]
    path = change_dir(change) + expected
    if path not in repo.files:  # exact name, not git-ignored (like akceptacja.yaml)
        return [f"{path} does not exist (exact name, not ignored by git)"]
    text = _read(repo, path)
    try:
        header, sections = _sections(text)
        problems = _field_problems(_fields(header))
        problems += _sum_problems(_sums(sections.get(SUMS_SECTION, [])), current_sums(repo, change, stage))
    except AcceptanceError as exc:
        raise AcceptanceError(f"{expected}: {exc}") from exc
    return [f"{expected}: {problem}" for problem in problems]
