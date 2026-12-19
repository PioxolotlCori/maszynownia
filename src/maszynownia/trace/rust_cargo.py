"""Cargo targets of a Rust file: which test binary nextest runs it in and its module path in that binary.

nextest names a test binary `<package>` (library), `<package>::bin/<bin>` (binary target) and
`<package>::<test>` (integration test), with the package name as written in Cargo.toml (no `-` to `_`). The
nearest Cargo.toml with a `[package]` above the file decides; workspace members work the same way.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class Target:
    binary: str  # the JUnit classname nextest writes for this target
    root: str  # crate root file, repo-relative
    order: int  # tie-break when two roots share a module directory: the library first

    @property
    def module_dir(self) -> str:
        """Directory of the root's child modules: `src/` for src/lib.rs, `src/bin/x/` for src/bin/x.rs."""
        root = PurePosixPath(self.root)
        if root.stem in ("lib", "main", "mod"):
            return f"{root.parent}/".removeprefix("./")
        return f"{root.parent / root.stem}/".removeprefix("./")


@dataclass(frozen=True)
class Placement:
    """Where nextest reports tests of a file, or why that cannot be told."""

    binary: str = ""
    modules: tuple[str, ...] = ()
    problem: str = ""


class CargoIndex:
    """Cargo manifests of one repository, read once."""

    def __init__(self, files: Collection[str], read: Callable[[str], str]) -> None:
        self._files = set(files)
        self._read = read
        self._manifests: dict[str, dict[str, object] | str] = {}

    def place(self, path: str) -> Placement:
        for parent in PurePosixPath(path).parents:
            manifest = str(parent / "Cargo.toml")
            data = self._load(manifest) if manifest in self._files else {}
            if isinstance(data, str):
                return Placement(problem=data)
            if "package" in data:
                package_dir = "" if str(parent) == "." else str(parent)
                targets = _targets(data, package_dir, self._files)
                return Placement(problem=targets) if isinstance(targets, str) else _placement(path, targets)
        return Placement(problem="no Cargo.toml with [package] above the file, so the test binary is unknown")

    def _load(self, manifest: str) -> dict[str, object] | str:
        if manifest not in self._manifests:
            try:
                self._manifests[manifest] = tomllib.loads(self._read(manifest))
            except tomllib.TOMLDecodeError as exc:
                self._manifests[manifest] = f"cannot read {manifest}: {exc}"
        return self._manifests[manifest]


def _placement(path: str, targets: list[Target]) -> Placement:
    """The target whose root is the file, else the one with the deepest module directory above it (library first)."""
    roots = [target for target in targets if target.root == path]
    if roots:
        return Placement(min(roots, key=lambda target: target.order).binary)
    owners = [target for target in targets if path.startswith(target.module_dir)]
    if not owners:
        return Placement(problem="the file belongs to no Cargo target (library, binary or integration test)")
    owner = min(owners, key=lambda target: (-len(target.module_dir), target.order))
    parts = PurePosixPath(path.removeprefix(owner.module_dir)).with_suffix("").parts
    modules = parts[:-1] if parts[-1] == "mod" else parts
    return Placement(owner.binary, tuple(modules))


def _targets(data: dict[str, object], package_dir: str, files: set[str]) -> list[Target] | str:
    package = data.get("package")
    name = package.get("name") if isinstance(package, dict) else None
    if not isinstance(name, str):
        return "Cargo.toml has no [package] name"
    prefix = f"{package_dir}/" if package_dir else ""
    found: list[Target] = []
    lib = _table(data, "lib")
    lib_path = prefix + str(lib.get("path", "src/lib.rs"))
    if lib_path in files:
        found.append(Target(name, lib_path, 0))
    auto_bins = package.get("autobins", True) is not False if isinstance(package, dict) else True
    for bin_name, root in _bins(data, prefix, name, files, auto_bins):
        found.append(Target(f"{name}::bin/{bin_name}", root, 1))
    auto_tests = package.get("autotests", True) is not False if isinstance(package, dict) else True
    for test_name, root in _tests(data, prefix, files, auto_tests):
        found.append(Target(f"{name}::{test_name}", root, 2))
    return found


def _table(data: dict[str, object], key: str) -> dict[str, object]:
    value = data.get(key)
    return value if isinstance(value, dict) else {}


def _declared(data: dict[str, object], key: str) -> list[tuple[str, str | None]]:
    entries = data.get(key)
    if not isinstance(entries, list):
        return []
    return [
        (str(entry["name"]), str(entry["path"]) if "path" in entry else None)
        for entry in entries
        if isinstance(entry, dict) and "name" in entry
    ]


def _auto(prefix: str, folder: str, files: set[str]) -> dict[str, str]:
    """`<folder>/x.rs` and `<folder>/x/main.rs` -> {x: path} (Cargo's target auto-discovery)."""
    found: dict[str, str] = {}
    for path in sorted(files):
        if not path.startswith(prefix + folder):
            continue
        parts = PurePosixPath(path.removeprefix(prefix + folder)).parts
        if len(parts) == 1 and parts[0].endswith(".rs"):
            found.setdefault(parts[0][:-3], path)
        elif parts[1:] == ("main.rs",):
            found.setdefault(parts[0], path)
    return found


def _merge(auto: dict[str, str], explicit: dict[str, str]) -> list[tuple[str, str]]:
    """Declared targets win: an auto-discovered target of the same name or the same file is dropped."""
    claimed = set(explicit.values())
    kept = {name: path for name, path in auto.items() if name not in explicit and path not in claimed}
    return sorted({**kept, **explicit}.items())


def _bins(data: dict[str, object], prefix: str, package: str, files: set[str], auto: bool) -> list[tuple[str, str]]:
    found = _auto(prefix, "src/bin/", files) if auto else {}
    if auto and prefix + "src/main.rs" in files:
        found[package] = prefix + "src/main.rs"
    explicit = {}
    for name, path in _declared(data, "bin"):
        default = found.get(name, prefix + f"src/bin/{name}.rs")
        explicit[name] = prefix + path if path is not None else default
    return _merge(found, explicit)


def _tests(data: dict[str, object], prefix: str, files: set[str], auto: bool) -> list[tuple[str, str]]:
    found = _auto(prefix, "tests/", files) if auto else {}
    explicit = {
        name: prefix + path if path is not None else found.get(name, prefix + f"tests/{name}.rs")
        for name, path in _declared(data, "test")
    }
    return _merge(found, explicit)
