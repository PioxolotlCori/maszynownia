"""Reading of lint manifests at a commit or on disk, shared by the separation rule and its repair check."""

from __future__ import annotations

import tomllib

from maszynownia.common import Repo

LINT_TABLES: dict[str, tuple[tuple[str, ...], ...]] = {
    "Cargo.toml": (("lints",), ("workspace", "lints")),
    "pyproject.toml": (("tool", "ruff"), ("tool", "mypy")),
}
_SHOWN = 3  # code paths named in the message
_UNREADABLE = object()
_HISTORY = 50  # commits of the main line touching a broken manifest that are searched for the one that broke it


def _table(doc: object, keys: tuple[str, ...]) -> object:
    for key in keys:
        if not isinstance(doc, dict):
            return None
        doc = doc.get(key)
    return doc


def _parse(text: str | None) -> object:
    if text is None:
        return {}
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return _UNREADABLE


def _strict(text: str | None) -> str | None:
    """None stays None; text with bytes that were not UTF-8 (decoded as surrogates) is unreadable."""
    if text is not None:
        text.encode("utf-8")  # raises UnicodeEncodeError on surrogates
    return text


def _linked(repo: Repo, path: str) -> bool:
    """The path or a directory on the way to it is a symlink on disk (tracked or not)."""
    full = repo.root / path
    return full.is_symlink() or any(parent.is_symlink() for parent in full.parents if repo.root in parent.parents)


def _state(repo: Repo, commit: str, path: str) -> object:
    """The manifest in `commit`: None when absent, its table, `_UNREADABLE` when not valid TOML or not UTF-8."""
    raw = repo.read_at(commit, path, raw=True)
    if raw is None:
        return None
    try:
        return _parse(_strict(raw))
    except UnicodeError:
        return _UNREADABLE
