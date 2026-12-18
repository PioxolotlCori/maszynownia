"""Rust markers and their nextest JUnit cases (ADR 0002, U4).

A marker in a `.rs` test file belongs to the test function whose span holds it (the body, or the comments directly
above its attributes). The expected case is exact: `classname` = the test binary from Cargo.toml, `name` = the
module path from the file path, the inline `mod` blocks around the test and the function name. A statically
ignored test (`#[ignore]`, also `#[ignore = "..."]` and `#[cfg_attr(..., ignore)]`) never covers a scenario.
"""

from __future__ import annotations

from collections.abc import Iterable

from maszynownia.trace.junit import Case
from maszynownia.trace.markers import MARKER, SPLIT, Marker, RustExpect
from maszynownia.trace.rust_cargo import CargoIndex
from maszynownia.trace.rust_scan import RustTest, scan_tests

OUTSIDE = "the marker is in no test function (its body or the comments directly above its attributes)"
IGNORED = "is ignored (#[ignore]): an ignored test does not cover a scenario"


def is_rust(path: str) -> bool:
    return path.endswith(".rs")


def _holder(tests: list[RustTest], offset: int) -> RustTest | None:
    return next((test for test in tests if test.start <= offset <= test.end), None)


def rust_markers(path: str, text: str, cargo: CargoIndex) -> list[Marker]:
    """Markers of one Rust file with the exact case each one expects."""
    tests = scan_tests(text)
    place = cargo.place(path)
    found: list[Marker] = []
    for match in MARKER.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        test = _holder(tests, match.start())
        if test is None:
            expect = RustExpect(problem=OUTSIDE)
        else:
            name = "::".join((*place.modules, *test.modules, test.name))
            expect = RustExpect(place.binary, name, test.ignored, test.line, place.problem)
        found.extend(
            Marker(sid, path, line, test.name if test else None, expect) for sid in SPLIT.split(match.group(1))
        )
    return found


def rust_cases(expect: RustExpect, cases: list[Case]) -> list[Case]:
    """Cases with exactly the expected binary and name."""
    if expect.problem:
        return []
    return [case for case in cases if case.classname == expect.binary and case.name == expect.name]


def rust_problem(expect: RustExpect, duplicated: set[tuple[str, str]]) -> str | None:
    """Why a Rust marker cannot pass whatever the report says, or None."""
    if expect.problem:
        return expect.problem
    if expect.ignored:
        return IGNORED
    if (expect.binary, expect.name) in duplicated:
        return f"is ambiguous: another test definition is also `{expect.binary}: {expect.name}`"
    return None


def duplicated_ids(markers: Iterable[Marker]) -> set[tuple[str, str]]:
    """Expected case IDs claimed by more than one test definition (e.g. a module file included twice)."""
    owners: dict[tuple[str, str], set[tuple[str, int]]] = {}
    for marker in markers:
        expect = marker.rust
        if expect is not None and not expect.problem:
            owners.setdefault((expect.binary, expect.name), set()).add((marker.path, expect.line))
    return {key for key, defs in owners.items() if len(defs) > 1}
