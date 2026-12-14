"""Layout rules L1-L6: what lives where in docs/, openspec/ and .masz/ (ADR 0001, 0002)."""

from __future__ import annotations

from maszynownia.common import LayoutConfig, Repo, RuleResult
from maszynownia.layout.adr import check_adrs
from maszynownia.layout.docs import check_docs_allowed, check_no_new_legacy_specs, check_no_scratch
from maszynownia.layout.specs import check_specs
from maszynownia.layout.workspace import check_workspace_ignored


def run_layout_rules(repo: Repo, config: LayoutConfig, base: str | None) -> list[RuleResult]:
    """Run every layout rule, in code order."""
    return [
        check_docs_allowed(repo, config),
        check_no_new_legacy_specs(repo, base),
        check_no_scratch(repo, config),
        check_workspace_ignored(repo),
        check_specs(repo),
        check_adrs(repo),
    ]


__all__ = ["run_layout_rules"]
