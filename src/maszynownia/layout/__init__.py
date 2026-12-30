"""Layout rules L1 and L3-L7: what lives where in docs/, openspec/ and .masz/ (ADR 0001, 0002)."""

from __future__ import annotations

from maszynownia.common import LayoutConfig, Repo, RuleResult
from maszynownia.layout.adr import check_adrs
from maszynownia.layout.architecture import check_architecture
from maszynownia.layout.docs import check_docs_allowed, check_no_scratch
from maszynownia.layout.specs import check_specs
from maszynownia.layout.workspace import check_workspace_ignored


def run_layout_rules(repo: Repo, config: LayoutConfig) -> list[RuleResult]:
    """Run every layout rule, in code order."""
    return [
        check_docs_allowed(repo, config),
        check_no_scratch(repo, config),
        check_workspace_ignored(repo),
        check_specs(repo),
        check_adrs(repo),
    ]


__all__ = ["check_architecture", "run_layout_rules"]
