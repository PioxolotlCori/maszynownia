"""Rust tests in cargo-nextest JUnit reports: `name` = module path + test, `classname` = binary ID (ADR 0002, U4).

nextest writes `<testcase name="config::tests::port" classname="my-crate">` for the library, `my-crate::bin/<bin>`
for binary targets and `my-crate::<test>` for integration tests in `tests/<test>.rs`. Ignored tests are not in the
report at all, so U4 sees them as missing.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from maszynownia.trace.junit import Case

_ANY_BIN = "bin/*"


@dataclass(frozen=True)
class RustTarget:
    """Where a test file sits in its crate: module path and which test binaries may contain it."""

    module: tuple[str, ...]
    binaries: tuple[str | None, ...]  # None = the library; "bin/*" = any binary target


def is_rust(path: str) -> bool:
    return path.endswith(".rs")


def _module(parts: tuple[str, ...]) -> tuple[str, ...]:
    """File path below a crate root file -> module path (`a/b.rs` -> a::b, `a/mod.rs` -> a, `main.rs` -> root)."""
    if parts in ((), ("main.rs",)):
        return ()
    names = [*parts[:-1], PurePosixPath(parts[-1]).stem]
    if names[-1] == "mod":
        names.pop()
    return tuple(names)


def target_of(path: str) -> RustTarget | None:
    """The crate position of a `.rs` file under `src/` or `tests/` (also inside a workspace member)."""
    parts = PurePosixPath(path).parts
    for index, part in enumerate(parts[:-1]):
        if part in ("src", "tests"):
            rel = parts[index + 1 :]
            return _tests_target(rel) if part == "tests" else _src_target(rel)
    return None


def _src_target(rel: tuple[str, ...]) -> RustTarget:
    if rel[0] == "bin":
        name = PurePosixPath(rel[1]).stem
        return RustTarget(_module(rel[2:]), (f"bin/{name}",))
    if rel == ("lib.rs",):
        return RustTarget((), (None,))
    if rel == ("main.rs",):
        return RustTarget((), (_ANY_BIN,))
    # A module of the library or of the main binary: the file tree alone cannot tell which.
    return RustTarget(_module(rel), (None, _ANY_BIN))


def _tests_target(rel: tuple[str, ...]) -> RustTarget:
    binary = PurePosixPath(rel[0]).stem
    return RustTarget(_module(rel[1:]), (binary,))


def _binary(classname: str) -> str | None:
    """`my-crate` -> None (library), `my-crate::bin/x` -> `bin/x`, `my-crate::api` -> `api`."""
    return classname.split("::", 1)[1] if "::" in classname else None


def _binary_fits(binary: str | None, allowed: tuple[str | None, ...]) -> bool:
    return any(
        binary == want or (want == _ANY_BIN and binary is not None and binary.startswith("bin/")) for want in allowed
    )


def rust_cases(path: str, test: str, cases: list[Case]) -> list[Case]:
    """Cases of test function `test` in file `path`: same name, module path below the file's module, fitting binary.

    A module path prefix (not equality) admits inline `mod tests { ... }` inside the file.
    """
    target = target_of(path)
    if target is None:
        return []
    depth = len(target.module)
    found = []
    for case in cases:
        names = tuple(case.name.split("::"))
        if names[-1] != test or names[:-1][:depth] != target.module:
            continue
        if _binary_fits(_binary(case.classname), target.binaries):
            found.append(case)
    return found


def ambiguous(matched: list[Case]) -> list[str]:
    """The matched cases as `binary: name` when they are not one test (several targets or inline modules)."""
    tests = sorted({f"{case.classname}: {case.name}" for case in matched})
    return tests if len(tests) > 1 else []
