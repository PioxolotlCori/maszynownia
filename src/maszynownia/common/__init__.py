"""Shared building blocks: result model, repo access, config, globs. Imports nothing from other modules."""

from maszynownia.common.config import (
    CONFIG_PATH,
    REVIEWED_GATES,
    ArchitectureConfig,
    Config,
    ConfigError,
    GatesConfig,
    LayoutConfig,
    RepoConfig,
    TraceConfig,
    load_config,
    parse_architecture,
    parse_config,
)
from maszynownia.common.findings import Finding, RuleResult, Status
from maszynownia.common.globs import matches
from maszynownia.common.repo import GitError, Repo, git, open_repo

__all__ = [
    "CONFIG_PATH",
    "REVIEWED_GATES",
    "ArchitectureConfig",
    "Config",
    "ConfigError",
    "Finding",
    "GatesConfig",
    "GitError",
    "LayoutConfig",
    "Repo",
    "RepoConfig",
    "RuleResult",
    "Status",
    "TraceConfig",
    "git",
    "load_config",
    "matches",
    "open_repo",
    "parse_architecture",
    "parse_config",
]
