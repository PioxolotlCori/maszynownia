"""`masz zamknij` (ADR 0019): apply the delta of a built change to the main spec and archive the change.

Everything is computed in memory first, so a refusal writes nothing. Nothing is committed.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from functools import partial
from pathlib import Path

from maszynownia.common import ConfigError, Repo, load_config
from maszynownia.trace.acceptance import (
    ACCEPTANCE,
    STAGES,
    AcceptanceError,
    Entry,
    active_changes,
    change_dir,
    checksum,
    current_sums,
    drift,
    read_acceptance,
    render_acceptance,
    stage_of,
)
from maszynownia.trace.found import find_markers
from maszynownia.trace.gates import task_progress, uncovered_scenarios, untested_scenarios
from maszynownia.trace.links import map_links, resolve, retarget
from maszynownia.trace.merge import MergeError, merge
from maszynownia.trace.specs import ARCHIVE_DIR, CHANGES_DIR, SPECS_DIR, load_specs

_CHANGE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_REVIEW = "recenzja.md"


class ClosingError(Exception):
    """The change cannot be closed; nothing was written."""


@dataclass
class _Plan:
    source: str  # the change directory
    target: str  # the archive directory
    # Contents to write, by the path they have after the move.
    writes: dict[str, bytes] = field(default_factory=dict)

    def moved(self, path: str) -> str:
        if path == self.source or path.startswith(self.source + "/"):
            return self.target + path[len(self.source) :]
        return path


def _inside(repo: Repo, path: str) -> None:
    """Refuse a path that a link (symlink, junction) leads somewhere else."""
    expected = os.path.join(os.path.realpath(repo.root), *path.split("/"))
    if os.path.normcase(os.path.realpath(repo.root / path)) != os.path.normcase(expected):
        raise ClosingError(f"{path} is or goes through a link")


def _change_files(repo: Repo, source: str) -> list[str]:
    """Every file of the change directory, ignored ones too: all of them move."""
    found = []
    for folder, directories, files in os.walk(repo.root / source):
        for name in [*directories, *files]:
            path = (Path(folder) / name).relative_to(repo.root).as_posix()
            _inside(repo, path)
            if name in files:
                found.append(path)
    return sorted(found)


def _accepted(repo: Repo, change: str) -> dict[str, Entry]:
    try:
        entries = read_acceptance(repo, change) or {}
    except AcceptanceError as exc:
        raise ClosingError(f"{ACCEPTANCE} is unreadable: {exc}") from exc
    if missing := [stage for stage in STAGES if stage not in entries]:
        raise ClosingError(f"no `{'` and `'.join(missing)}` acceptance")
    problems = [p for stage in STAGES for p in drift(entries[stage].sha256, current_sums(repo, change, stage))]
    if problems:
        raise ClosingError("the acceptance is not current: " + "; ".join(problems))
    return entries


def _built(repo: Repo, change: str) -> None:
    """Every task is ticked and every scenario of the delta has a task and a test."""
    done, total = task_progress(repo, change)
    if not total or done != total:
        raise ClosingError(f"{total - done} of {total} task(s) in tasks.md are not ticked")
    try:
        config = load_config(repo.root)
    except ConfigError as exc:
        raise ClosingError(f"config: {exc}") from exc
    docs = load_specs(repo)
    marked = {marker.sid for marker in find_markers(repo, config.trace)}
    findings = uncovered_scenarios(repo, change, docs) + untested_scenarios(repo, change, docs, marked)
    if findings:
        raise ClosingError("; ".join(finding.message for finding in findings))


def _purposes(cel: list[str]) -> dict[str, str]:
    purposes = {}
    for item in cel:
        capability, mark, sentence = item.partition(":")
        if not mark or not sentence.strip() or "\n" in sentence or capability.strip() in purposes:
            raise ClosingError(f'--cel is "<capability>: <one sentence>", once per capability, not {item!r}')
        purposes[capability.strip()] = sentence.strip()
    return purposes


def _text(repo: Repo, path: str) -> str:
    try:
        return (repo.root / path).read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ClosingError(f"{path} is not UTF-8") from exc


def _exists(repo: Repo) -> Callable[[str], bool]:
    return lambda path: (repo.root / path).exists()


def _merge_specs(repo: Repo, plan: _Plan, cel: dict[str, str]) -> None:
    prefix = plan.source + "/specs/"
    deltas = [path for path in repo.files if path.startswith(prefix) and path.endswith("/spec.md")]
    if not deltas:
        raise ClosingError("the change has no delta spec")
    for delta in deltas:
        capability = delta.removeprefix(prefix).removesuffix("/spec.md")
        main = SPECS_DIR + capability + "/spec.md"
        _inside(repo, main)
        text = retarget(
            _text(repo, delta).removeprefix("\ufeff"),
            os.path.dirname(delta),
            os.path.dirname(main),
            plan.moved,
            _exists(repo),
        )
        old = _text(repo, main) if (repo.root / main).exists() else None
        purpose = cel.pop(capability, None)
        try:
            merged = merge(old, text, None if purpose is None else (capability, purpose))
        except MergeError as exc:
            raise ClosingError(f"{capability}: {exc}") from exc
        plan.writes[main] = merged.encode("utf-8")
    if cel:
        raise ClosingError(f"--cel names {sorted(cel)[0]!r}, which has no delta in this change")


def _review_note(old: str, line: str) -> str:
    if not old.strip():
        return f"# Recenzja\n\n{line}\n"
    last = old.rstrip().splitlines()[-1]
    gap = "\n" if last.lstrip().startswith("- ") else "\n\n"
    return old.rstrip() + gap + line + "\n"


def _move_files(repo: Repo, plan: _Plan, note: str) -> dict[str, str]:
    """Rewrite links of the markdown files that move and add the review note; texts by name in the change."""
    texts = {}
    for path in _change_files(repo, plan.source):
        if not path.endswith(".md"):
            continue
        name = path.removeprefix(plan.source + "/")
        try:
            old = (repo.root / path).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue  # moved as it is
        new = retarget(old, os.path.dirname(path), os.path.dirname(plan.moved(path)), plan.moved, _exists(repo))
        texts[name] = new
        if new != old:
            plan.writes[plan.moved(path)] = new.encode("utf-8")
    texts[_REVIEW] = _review_note(texts.get(_REVIEW, ""), note)
    plan.writes[f"{plan.target}/{_REVIEW}"] = texts[_REVIEW].encode("utf-8")
    return texts


def _new_sums(repo: Repo, plan: _Plan, entries: dict[str, Entry], texts: dict[str, str]) -> None:
    """The content was checked before the move: who, when and the note stay, the checksums follow the new links."""
    updated = {}
    for stage, entry in entries.items():
        sums = {}
        for name, digest in entry.sha256.items():
            path = f"{plan.target}/{name}"
            changed = path in plan.writes and stage_of(name) == stage
            sums[name] = checksum(name, texts[name]) if changed else digest
        updated[stage] = replace(entry, sha256=sums)
    plan.writes[f"{plan.target}/{ACCEPTANCE}"] = render_acceptance(updated).encode("utf-8")


def _linkers(repo: Repo, plan: _Plan) -> list[str]:
    """Files outside the change that still name the old directory or link into it."""
    change = plan.source.removeprefix(CHANGES_DIR)
    mention = re.compile(rf"changes/{re.escape(change)}/")
    found = []
    for path in repo.files:
        if path.startswith(plan.source + "/"):
            continue
        written = plan.writes.get(path)
        text = written.decode("utf-8") if written is not None else repo.read(path)
        targets: list[str] = []
        if path.endswith(".md"):
            map_links(text, partial(_collect, targets))
        directory = os.path.dirname(path)
        if mention.search(text) or any(plan.moved(t) != t for t in (resolve(directory, x) for x in targets) if t):
            found.append(path)
    return found


def _collect(targets: list[str], target: str) -> str:
    targets.append(target)
    return target


def _write(repo: Repo, plan: _Plan) -> None:
    """Move the directory and write; on an operating system error put everything back."""
    source, target = repo.root / plan.source, repo.root / plan.target
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
    except OSError as exc:
        raise ClosingError(f"cannot move {plan.source}: {exc}") from exc
    before: dict[Path, bytes | None] = {}
    try:
        for name, content in plan.writes.items():
            path = repo.root / name
            before[path] = path.read_bytes() if path.exists() else None
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    except OSError as exc:
        for path, old in before.items():
            if old is None:
                path.unlink(missing_ok=True)
                if not path.is_relative_to(target) and not any(path.parent.iterdir()):
                    shutil.rmtree(path.parent)
            else:
                path.write_bytes(old)
        target.rename(source)
        raise ClosingError(f"cannot write: {exc}") from exc


def _start(repo: Repo, change: str, today: date) -> _Plan:
    if not _CHANGE_ID.match(change) or ".." in change or change == "archive" or change not in active_changes(repo):
        raise ClosingError(f"no active change {change!r} under openspec/changes/")
    plan = _Plan(change_dir(change).rstrip("/"), f"{ARCHIVE_DIR}{today.isoformat()}-{change}")
    for path in (plan.source, plan.target):
        _inside(repo, path)
    if (repo.root / plan.target).exists():
        raise ClosingError(f"{plan.target} already exists")
    return plan


def close(repo: Repo, change: str, note: str, cel: list[str], today: date) -> str:
    """Close a built change and return the report for the caller; ClosingError writes nothing."""
    plan = _start(repo, change, today)
    note = " ".join(note.split())
    if not note:
        raise ClosingError('--recenzja is "<who>: <result>" of the review of the diff')
    entries = _accepted(repo, change)
    _built(repo, change)
    _merge_specs(repo, plan, _purposes(cel))
    specs = sorted(plan.writes)
    texts = _move_files(repo, plan, f"- {today.isoformat()} {note}")
    _new_sums(repo, plan, entries, texts)
    linkers = _linkers(repo, plan)
    _write(repo, plan)
    lines = [f"{change}: closed", f"moved: {plan.source}/ -> {plan.target}/"]
    lines.extend(f"written: {path}" for path in specs + sorted(set(plan.writes) - set(specs)))
    lines.extend(f"still points at {plan.source}/ (not changed): {path}" for path in linkers)
    lines.append("nothing is committed: run `masz check --base --junit <report>`, then commit")
    return "\n".join(lines)
