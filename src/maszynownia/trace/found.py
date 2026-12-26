"""All test markers of a repository: Rust and GDScript files through their scanners, the rest through
`[trace] test_def`."""

from __future__ import annotations

from maszynownia.common import Repo, TraceConfig, matches
from maszynownia.trace.godot import godot_markers, is_godot
from maszynownia.trace.markers import Marker, markers_in
from maszynownia.trace.rust import is_rust, rust_markers
from maszynownia.trace.rust_cargo import CargoIndex


def find_markers(repo: Repo, config: TraceConfig) -> list[Marker]:
    """All markers in the files matched by `[trace] tests`."""
    tests = [path for path in repo.files if matches(path, config.tests)]
    found = [
        marker
        for path in tests
        if not is_rust(path) and not is_godot(path)
        for marker in markers_in(path, repo.read(path), config.test_def)
    ]
    rust = [(path, repo.read(path)) for path in tests if is_rust(path)]
    if rust:
        found.extend(rust_markers(rust, CargoIndex(repo.files, repo.read)))
    godot = [(path, repo.read(path)) for path in tests if is_godot(path)]
    if godot:
        found.extend(godot_markers(godot, repo.files))
    return found
