"""L4: the session working memory .masz/tmp/ never reaches git."""

from __future__ import annotations

from maszynownia.common import Finding, Repo, RuleResult

WORKSPACE = ".masz/tmp/"
_PROBE = WORKSPACE + "probe"


def check_workspace_ignored(repo: Repo) -> RuleResult:
    """L4: nothing under .masz/tmp/ is tracked and .gitignore ignores the directory."""
    findings = [
        Finding("L4", path, "tracked by git; .masz/tmp/ is session memory, remove it with `git rm --cached`")
        for path in repo.tracked(WORKSPACE)
    ]
    if not repo.is_ignored(_PROBE):
        findings.append(Finding("L4", ".gitignore", "does not ignore .masz/tmp/ (add the line `.masz/tmp/`)"))
    return RuleResult("L4", ".masz/tmp/ is ignored and untracked", findings)
