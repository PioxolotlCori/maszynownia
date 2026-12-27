"""U7: a requirement enters, changes or leaves the main spec only through an accepted change archived in this diff."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterable
from dataclasses import dataclass

from maszynownia.common import CONFIG_PATH, Finding, GitError, Repo, RuleResult, Status
from maszynownia.trace.acceptance import AcceptanceError, change_dir, read_acceptance
from maszynownia.trace.links import pointed
from maszynownia.trace.merge import (
    ADDED,
    MODIFIED,
    REMOVED,
    Block,
    block_lines,
    requirement_blocks,
    same_requirement,
)
from maszynownia.trace.specs import ARCHIVE_DIR, SPECS_DIR, parse_spec

_SECTION = re.compile(r"^##[ \t]")
_LISTED = 3
_ARCHIVE_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
_RENAMED_FROM = re.compile(r"FROM:[ \t]*`?###[ \t]+Requirement:[ \t]*([^`]+?)[ \t]*`?[ \t]*$", re.MULTILINE)


@dataclass(frozen=True)
class _Block:
    rid: str | None
    name: str
    text: str


def _blocks(path: str, text: str) -> dict[str, _Block]:
    """Requirement blocks of a main spec keyed by ID (by name without one), text without blank-line noise."""
    lines = text.splitlines()
    doc = parse_spec(path, text, None)
    starts = [req.line - 1 for req in doc.requirements]
    blocks = {}
    for index, req in enumerate(doc.requirements):
        end = starts[index + 1] if index + 1 < len(starts) else len(lines)
        body = lines[starts[index] : end]
        cut = next((n for n, line in enumerate(body[1:], start=1) if _SECTION.match(line)), len(body))
        kept = "\n".join(line.rstrip() for line in body[:cut] if line.strip())
        blocks[req.rid or f"name:{req.name}"] = _Block(req.rid, req.name, kept)
    return blocks


def _changed(old: dict[str, _Block], new: dict[str, _Block]) -> list[_Block]:
    keys = sorted(set(old) | set(new))
    return [new.get(key) or old[key] for key in keys if old.get(key) != new.get(key)]


def new_archives(repo: Repo, base: str | None) -> list[str]:
    """Change IDs (`archive/<dir>`) archived in this diff; without a base every archived change."""
    names = _archive_dirs(path for path in repo.files if path.startswith(ARCHIVE_DIR))
    if base is not None and names:
        names -= _archive_dirs(repo.files_at(base, ARCHIVE_DIR))
    return [f"archive/{name}" for name in sorted(names)]


def _archive_dirs(paths: Iterable[str]) -> set[str]:
    rests = (path.removeprefix(ARCHIVE_DIR) for path in paths)
    return {rest.split("/", 1)[0] for rest in rests if "/" in rest}


def _accepted_deltas(repo: Repo, base: str, capability: str) -> list[str]:
    """Delta texts of the capability from changes archived in this diff whose spec was accepted."""
    texts = []
    for change in new_archives(repo, base):
        try:
            entries = read_acceptance(repo, change) or {}
        except AcceptanceError:
            continue
        delta = f"{change_dir(change)}specs/{capability}/spec.md"
        if "spec" in entries and delta in repo.files:
            texts.append(repo.read(delta))
    return texts


def _covered(block: _Block, deltas: list[str]) -> bool:
    by_id = re.compile(rf"^\*\*ID\*\*:[ \t]*{re.escape(block.rid)}[ \t]*$", re.MULTILINE) if block.rid else None
    by_name = re.compile(rf"^###[ \t]+Requirement:[ \t]*{re.escape(block.name)}[ \t]*$", re.MULTILINE)
    return any((by_id is not None and by_id.search(text)) or by_name.search(text) for text in deltas)


@dataclass(frozen=True)
class _Claim:
    """What one archived delta of this diff says about one requirement of a capability."""

    archive: str  # `archive/<date>-<id>`
    step: int  # order within the archive: renamed, removed, then added and modified
    kind: str  # "renamed" (only hides older claims), REMOVED, ADDED or MODIFIED
    rid: str | None
    name: str
    body: str = ""
    delta: str = ""  # path of the delta

    @property
    def date(self) -> str:
        match = _ARCHIVE_DATE.match(self.archive.removeprefix("archive/"))
        return match[1] if match else ""

    def same(self, other: _Claim) -> bool:
        if self.rid and other.rid:
            return self.rid == other.rid
        return self.name == other.name

    def hides(self, older: _Claim) -> bool:
        """Later wins: by the date of the archive, within one archive by the order of the operations."""
        later = self.date > older.date or (self.archive == older.archive and self.step > older.step)
        return later and self.same(older)


def _claims(repo: Repo, change: str, path: str) -> list[_Claim]:
    text = repo.read(path).removeprefix("\ufeff")
    claims = [_Claim(change, 0, "renamed", None, name) for name in _RENAMED_FROM.findall(text)]
    for block in requirement_blocks(text):
        if block.section in (ADDED, MODIFIED, REMOVED):
            step = 1 if block.section == REMOVED else 2
            body = "\n".join(block_lines(text, block))
            claims.append(_Claim(change, step, block.section, block.rid, block.name, body, path))
    return claims


def _archived_claims(repo: Repo, base: str) -> dict[str, list[_Claim]]:
    """Claims of the archives of this diff by capability."""
    found: dict[str, list[_Claim]] = {}
    for change in new_archives(repo, base):
        prefix = change_dir(change) + "specs/"
        for path in repo.files:
            if path.startswith(prefix) and path.endswith("/spec.md"):
                capability = path.removeprefix(prefix).removesuffix("/spec.md")
                found.setdefault(capability, []).extend(_claims(repo, change, path))
    return found


def _same_text(claim: _Claim, main: str, body: str) -> bool:
    """Equal up to white space at line ends, blank lines and relative links that point at the same file.

    A link of the delta may be written for the archive, for the change before it moved, or for the main spec.
    """

    def words(text: str, directory: str) -> list[str]:
        return [line.rstrip() for line in pointed(text, directory).splitlines() if line.strip()]

    name = claim.archive.removeprefix("archive/")
    match = _ARCHIVE_DATE.match(name)
    delta = posixpath.dirname(claim.delta)
    opened = delta.replace(f"changes/{claim.archive}/", f"changes/{match[2] if match else name}/", 1)
    wanted = words(body, posixpath.dirname(main))
    return any(words(claim.body, directory) == wanted for directory in (delta, opened, posixpath.dirname(main)))


def _holds(claim: _Claim, main: str, text: str, blocks: list[Block]) -> bool:
    if claim.kind == "renamed":
        return True
    if claim.kind == REMOVED:
        return not any(block.rid == claim.rid if claim.rid else block.name == claim.name for block in blocks)
    found = [block for block in blocks if any(same_requirement(block, claim.rid, claim.name))]
    return any(_same_text(claim, main, "\n".join(block_lines(text, block))) for block in found)


def _left_beside_its_replacement(claim: _Claim, claims: list[_Claim], blocks: list[Block]) -> bool:
    """A removal by name is not done while a block of that name is not the one ADDED under a new ID."""
    if claim.kind != REMOVED or claim.rid:
        return False
    new = {
        other.rid
        for other in claims
        if other.kind == ADDED and other.rid and other.same(claim) and (other.hides(claim) or other.date == claim.date)
    }
    return bool(new) and any(block.name == claim.name and block.rid not in new for block in blocks)


def _content_findings(repo: Repo, base: str) -> list[Finding]:
    """The main spec says what the deltas archived in this diff say, the last one per requirement."""
    findings: list[Finding] = []
    for capability, claims in sorted(_archived_claims(repo, base).items()):
        main = f"{SPECS_DIR}{capability}/spec.md"
        text = repo.read(main) if main in repo.files else ""
        blocks = requirement_blocks(text)
        kept = [claim for claim in claims if not any(other.hides(claim) for other in claims)]
        wrong = {}
        for claim in claims:
            if _left_beside_its_replacement(claim, claims, blocks):
                wrong[claim.name] = f"{claim.name} is still there although {claim.archive} REMOVED it"
        for claim in kept:
            # Archives of one day have no order between them: any of them may be the last.
            if not any(_holds(other, main, text, blocks) for other in kept if other.same(claim)):
                label = claim.rid or claim.name
                what = "is still there" if claim.kind == REMOVED else "is missing or differs"
                wrong[label] = f"{label} {what} although {claim.archive} {claim.kind.split()[0]} it"
        findings.extend(Finding("U7", main, message) for message in wrong.values())
    return findings


def _file_findings(repo: Repo, base: str, path: str) -> list[Finding]:
    old_text = repo.read_at(base, path)
    old = _blocks(path, old_text) if old_text is not None else {}
    new = _blocks(path, repo.read(path)) if path in repo.files else {}
    changed = _changed(old, new)
    if not changed:
        return []
    deltas = _accepted_deltas(repo, base, path.removeprefix(SPECS_DIR).removesuffix("/spec.md"))
    loose = [block.rid or block.name for block in changed if not _covered(block, deltas)]
    if not loose:
        return []
    listed = ", ".join(loose[:_LISTED]) + (", ..." if len(loose) > _LISTED else "")
    message = (
        f"{len(loose)} requirement(s) added, changed or removed without an accepted change archived in this diff "
        f"({listed}); write a delta in openspec/changes/<id>/, get it accepted, archive it"
    )
    return [Finding("U7", path, message)]


def check_origin(repo: Repo, base: str | None) -> RuleResult:
    """U7: requirements of openspec/specs/ come only from accepted changes archived in the same diff."""
    title = "main spec changes come from accepted, archived changes"
    current = sorted(path for path in repo.files if path.startswith(SPECS_DIR) and path.endswith("/spec.md"))
    if base is None:
        if any(_blocks(path, repo.read(path)) for path in current):
            message = "no --base given, cannot tell where the requirements of the main spec came from"
            return RuleResult("U7", title, [Finding("U7", SPECS_DIR, message, Status.UNMEASURED)])
        return RuleResult("U7", title)
    try:
        if repo.read_at(base, CONFIG_PATH) is None:
            return RuleResult("U7", title)  # the repo enters the rules in this diff: its specs are the starting point
        before = {path for path in repo.files_at(base, SPECS_DIR) if path.endswith("/spec.md")}
        findings = [finding for path in sorted(before | set(current)) for finding in _file_findings(repo, base, path)]
        findings.extend(_content_findings(repo, base))
    except GitError as exc:
        return RuleResult(
            "U7", title, [Finding("U7", SPECS_DIR, f"cannot read base {base!r}: {exc}", Status.UNMEASURED)]
        )
    return RuleResult("U7", title, findings)
