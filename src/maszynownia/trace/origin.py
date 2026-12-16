"""U7: a requirement enters, changes or leaves the main spec only through an accepted change archived in this diff."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from maszynownia.common import CONFIG_PATH, Finding, GitError, Repo, RuleResult, Status
from maszynownia.trace.acceptance import AcceptanceError, change_dir, read_acceptance
from maszynownia.trace.specs import ARCHIVE_DIR, SPECS_DIR, parse_spec

_SECTION = re.compile(r"^##[ \t]")
_LISTED = 3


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
    except GitError as exc:
        return RuleResult(
            "U7", title, [Finding("U7", SPECS_DIR, f"cannot read base {base!r}: {exc}", Status.UNMEASURED)]
        )
    return RuleResult("U7", title, findings)
