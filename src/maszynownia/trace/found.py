"""All test markers of a repository: Rust files through the Rust scanner, the rest through `[trace] test_def`."""

from __future__ import annotations

from maszynownia.common import Repo, TraceConfig, matches
from maszynownia.trace.markers import Marker, markers_in
from maszynownia.trace.rust import is_rust, rust_markers
from maszynownia.trace.rust_cargo import CargoIndex


def find_markers(repo: Repo, config: TraceConfig) -> list[Marker]:
    """All markers in the files matched by `[trace] tests`."""
    tests = [path for path in repo.files if matches(path, config.tests)]
    found = [
        marker for path in tests if not is_rust(path) for marker in markers_in(path, repo.read(path), config.test_def)
    ]
    rust = [(path, repo.read(path)) for path in tests if is_rust(path)]
    if rust:
        found.extend(rust_markers(rust, CargoIndex(repo.files, repo.read)))
    return found
