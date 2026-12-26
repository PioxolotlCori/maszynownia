"""L1 and L3: what may live in docs/ and where working notes must not end up."""

from __future__ import annotations

import fnmatch
import re

from maszynownia.common import Finding, LayoutConfig, Repo, RuleResult, matches

_WORD_SPLIT = re.compile(r"[\W_]+")


def check_docs_allowed(repo: Repo, config: LayoutConfig) -> RuleResult:
    """L1: every file under docs/ matches the allowlist (defaults + [layout] docs_allow)."""
    findings = [
        Finding("L1", path, "not an allowed docs/ path (see [layout] docs_allow in .masz/config.toml)")
        for path in repo.files
        if path.startswith("docs/") and not matches(path, config.docs_allow)
    ]
    return RuleResult("L1", "docs/ holds only allowed paths", findings)


def _scratch_word(path: str, patterns: tuple[str, ...]) -> str | None:
    for segment in path.split("/"):
        for word in _WORD_SPLIT.split(segment.lower()):
            if word and any(fnmatch.fnmatchcase(word, pattern) for pattern in patterns):
                return word
    return None


def _in_scratch_scope(path: str) -> bool:
    return path.startswith("docs/") or (path.startswith("openspec/") and not path.startswith("openspec/changes/"))


def check_no_scratch(repo: Repo, config: LayoutConfig) -> RuleResult:
    """L3: no working-note files in docs/ or openspec/ outside openspec/changes/ (they belong in .masz/tmp/)."""
    findings = []
    for path in repo.files:
        if not _in_scratch_scope(path):
            continue
        word = _scratch_word(path, config.scratch_words)
        if word is not None:
            message = f"working file ({word!r}); keep it in .masz/tmp/ or openspec/changes/<id>/"
            findings.append(Finding("L3", path, message))
    return RuleResult("L3", "no working notes in docs/ and openspec/specs/", findings)
