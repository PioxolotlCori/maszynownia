"""Rust markers and their nextest JUnit cases (ADR 0002, U4).

A marker in a `.rs` test file belongs to the test function whose span holds it (the body, or the comments directly
above its attributes). The expected case is exact: `classname` = the test binary from Cargo.toml, `name` = the
module path from the file path, the inline `mod` blocks around the test and the function name. A statically
ignored test (`#[ignore]`, also `#[ignore = "..."]` and `#[cfg_attr(..., ignore)]`) never covers a scenario, and
neither does one whose expected case another test definition (marked or not, e.g. a `#[cfg]` twin) also has.
"""

from __future__ import annotations

from maszynownia.trace.junit import Case
from maszynownia.trace.markers import MARKER, SPLIT, Marker, RustExpect
from maszynownia.trace.rust_cargo import CargoIndex, Placement
from maszynownia.trace.rust_scan import RustTest, scan_tests

OUTSIDE = "the marker is in no test function (its body or the comments directly above its attributes)"
IGNORED = "is ignored (#[ignore]): an ignored test does not cover a scenario"


def is_rust(path: str) -> bool:
    return path.endswith(".rs")


def _holder(tests: list[RustTest], offset: int) -> RustTest | None:
    return next((test for test in tests if test.start <= offset <= test.end), None)


Scanned = tuple[str, str, list[RustTest], Placement]


def _full_name(place: Placement, test: RustTest) -> str:
    return "::".join((*place.modules, *test.modules, test.name))


def _duplicates(scanned: list[Scanned]) -> set[tuple[str, str]]:
    owners: dict[tuple[str, str], int] = {}
    for _, _, tests, place in scanned:
        if not place.problem:
            for test in tests:
                key = (place.binary, _full_name(place, test))
                owners[key] = owners.get(key, 0) + 1
    return {key for key, count in owners.items() if count > 1}


def _scan(files: list[tuple[str, str]], cargo: CargoIndex) -> list[Scanned]:
    return [(path, text, scan_tests(text), cargo.place(path)) for path, text in files]


def duplicated_definitions(files: list[tuple[str, str]], cargo: CargoIndex) -> set[tuple[str, str]]:
    """Expected cases (binary, name) that more than one test definition in these files would produce."""
    return _duplicates(_scan(files, cargo))


def rust_markers(files: list[tuple[str, str]], cargo: CargoIndex) -> list[Marker]:
    """Markers of all scanned Rust files, each with the exact case it expects (duplicates over all definitions)."""
    scanned = _scan(files, cargo)
    duplicated = _duplicates(scanned)
    found: list[Marker] = []
    for path, text, tests, place in scanned:
        for match in MARKER.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            test = _holder(tests, match.start())
            if test is None:
                expect = RustExpect(problem=OUTSIDE)
            else:
                name = _full_name(place, test)
                expect = RustExpect(place.binary, name, test.ignored, (place.binary, name) in duplicated, place.problem)
            name_of = test.name if test else None
            found.extend(Marker(sid, path, line, name_of, expect) for sid in SPLIT.split(match.group(1)))
    return found


def rust_cases(expect: RustExpect, cases: list[Case]) -> list[Case]:
    """Cases with exactly the expected binary and name."""
    if expect.problem:
        return []
    return [case for case in cases if case.classname == expect.binary and case.name == expect.name]


def rust_problem(expect: RustExpect) -> str | None:
    """Why a Rust marker cannot pass whatever the report says, or None."""
    if expect.problem:
        return expect.problem
    if expect.ignored:
        return IGNORED
    if expect.duplicate:
        return f"is ambiguous: another test definition is also `{expect.binary}: {expect.name}` (e.g. a #[cfg] twin)"
    return None
