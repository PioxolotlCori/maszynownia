"""All test markers of a repository: Rust files through the Rust scanner, the rest through `[trace] test_def`."""

from __future__ import annotations

from maszynownia.common import Repo, TraceConfig, matches
from maszynownia.trace.markers import Marker, markers_in
from maszynownia.trace.rust import is_rust, rust_markers
from maszynownia.trace.rust_cargo import CargoIndex


def find_markers(repo: Repo, config: TraceConfig) -> list[Marker]:
    """All markers in the files matched by `[trace] tests`."""
    cargo = CargoIndex(repo.files, repo.read)
    found = []
    for path in repo.files:
        if not matches(path, config.tests):
            continue
        text = repo.read(path)
        found.extend(rust_markers(path, text, cargo) if is_rust(path) else markers_in(path, text, config.test_def))
    return found
