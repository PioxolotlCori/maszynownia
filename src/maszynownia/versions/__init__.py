"""Pinned rule versions (ADR 0016): the tags of the rule repositories this repo was last fully checked against.

`.masz/wersje.toml` names each rule repository (a table with `repo` and `tag`). A pin is clean when its tag is the
newest `vMAJOR.MINOR.PATCH` tag of that repository and dirty when a newer one exists: the repo then runs on rules
that are no longer current, and bumping the pin is a gate PR that passes the full check of the new rules.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass

from maszynownia.common import GitError, Repo, git

VERSIONS_PATH = ".masz/wersje.toml"
_TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")  # ASCII, no leading zeros
_KEYS = {"repo", "tag"}

# repo URL or path -> tag names; raises GitError when the repository cannot be read
TagLister = Callable[[str], list[str]]


class VersionsError(Exception):
    """`.masz/wersje.toml` is missing or not valid."""


@dataclass(frozen=True)
class Pin:
    name: str
    repo: str
    tag: str


@dataclass(frozen=True)
class PinState:
    pin: Pin
    newest: str | None = None
    error: str | None = None

    @property
    def state(self) -> str:
        if self.error is not None:
            return "unmeasured"
        return "clean" if self.newest == self.pin.tag else "dirty"


def _version(tag: str) -> tuple[int, int, int] | None:
    match = _TAG.match(tag)
    return (int(match[1]), int(match[2]), int(match[3])) if match else None


def parse_versions(text: str) -> list[Pin]:
    """Pins from the file text (raises VersionsError: unknown keys are an error, not a silent default)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise VersionsError(f"{VERSIONS_PATH} is not valid TOML: {exc}") from exc
    pins = []
    for name, table in data.items():
        if not isinstance(table, dict) or set(table) != _KEYS:
            raise VersionsError(f"[{name}] in {VERSIONS_PATH} needs exactly the keys repo and tag")
        repo, tag = table["repo"], table["tag"]
        if not isinstance(repo, str) or not repo.strip() or repo.startswith("-"):
            raise VersionsError(f"[{name}] repo must be a non-empty URL or path not starting with -")
        if not isinstance(tag, str) or _version(tag) is None:
            raise VersionsError(f"[{name}] tag must look like vMAJOR.MINOR.PATCH, got {tag!r}")
        pins.append(Pin(name, repo, tag))
    if not pins:
        raise VersionsError(f"{VERSIONS_PATH} pins nothing: add a table with repo and tag")
    return pins


def load_versions(repo: Repo) -> list[Pin]:
    if VERSIONS_PATH not in repo.files:
        raise VersionsError(f"{VERSIONS_PATH} not found: the repo pins no rule versions")
    return parse_versions(repo.read(VERSIONS_PATH))


def remote_tags(root: Repo) -> TagLister:
    """Tags of a remote repository through `git ls-remote` (works for URLs and local paths)."""

    def lister(url: str) -> list[str]:
        out = git(root.root, "ls-remote", "--tags", "--refs", "--", url)
        return [line.split("\t", 1)[1].removeprefix("refs/tags/") for line in out.splitlines() if "\t" in line]

    return lister


def check_pins(pins: list[Pin], tags_of: TagLister) -> list[PinState]:
    """State of each pin; a repository that cannot be read or lacks the pinned tag is unmeasured, never clean."""
    states = []
    for pin in pins:
        try:
            tags = tags_of(pin.repo)
        except GitError as exc:
            states.append(PinState(pin, error=f"cannot list tags of {pin.repo}: {exc}"))
            continue
        if pin.tag not in tags:
            states.append(PinState(pin, error=f"tag {pin.tag} not found in {pin.repo}"))
            continue
        versions = [(version, tag) for tag in tags if (version := _version(tag)) is not None]
        states.append(PinState(pin, newest=max(versions)[1]))
    return states


__all__ = [
    "VERSIONS_PATH",
    "Pin",
    "PinState",
    "VersionsError",
    "check_pins",
    "load_versions",
    "parse_versions",
    "remote_tags",
]
