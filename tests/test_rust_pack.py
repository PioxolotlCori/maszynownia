"""Rust language pack: nextest JUnit cases matched exactly to marked tests (U4), static #[ignore], pack globs."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
from conftest import MARK, commit, git, requirement, spec, write_file

from maszynownia.cli import main
from maszynownia.trace.rust import duplicated_definitions
from maszynownia.trace.rust_cargo import CargoIndex

ROOT = Path(__file__).resolve().parents[1]
PACK = tomllib.loads((ROOT / "packs/rust/pack.toml").read_text(encoding="utf-8"))

# A real cargo-nextest 0.9 report (profile ci, `--workspace`) of the workspace written by `workspace()` below,
# trimmed to the attributes masz reads. Ignored tests (alpha config::tests::skipped, api v2::ok) are not in it.
NEXTEST = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites name="nextest-run" tests="12" failures="1">
  <testsuite name="alpha-pkg::web"><testcase name="shared" classname="alpha-pkg::web"/></testsuite>
  <testsuite name="beta">
    <testcase name="config::tests::shared" classname="beta"/>
    <testcase name="config::tests::skipped" classname="beta"/>
  </testsuite>
  <testsuite name="alpha-pkg::bin/tool"><testcase name="tests::shared" classname="alpha-pkg::bin/tool"/></testsuite>
  <testsuite name="alpha-pkg">
    <testcase name="config::tests::failing" classname="alpha-pkg"><failure message="f"/></testcase>
    <testcase name="config::tests::shared" classname="alpha-pkg"/>
    <testcase name="config::tests::deeper::shared" classname="alpha-pkg"/>
    <testcase name="tests::shared" classname="alpha-pkg"/>
  </testsuite>
  <testsuite name="alpha-pkg::api">
    <testcase name="v1::ok" classname="alpha-pkg::api"/>
    <testcase name="shared" classname="alpha-pkg::api"/>
  </testsuite>
  <testsuite name="alpha-pkg::bin/alpha-pkg">
    <testcase name="tests::shared" classname="alpha-pkg::bin/alpha-pkg"/>
  </testsuite>
  <testsuite name="alpha-pkg::bin/multi"><testcase name="tests::shared" classname="alpha-pkg::bin/multi"/></testsuite>
</testsuites>
"""

PACKAGE = '[package]\nname = "{}"\nversion = "0.1.0"\nedition = "2021"\n'
IN_MOD = "fn main() {{}}\n#[cfg(test)]\nmod tests {{\n{}}}\n"


def rust_fn(name: str, sid: str = "", attrs: str = "#[test]\n") -> str:
    marker = f"    // {MARK} {sid}\n" if sid else ""
    return f"{attrs}fn {name}() {{\n{marker}}}\n"


def workspace(repo: Path, **override: str) -> None:
    """The workspace nextest ran on: package alpha-pkg (lib, main, two bins, two integration tests) and beta."""
    files = {
        "Cargo.toml": '[workspace]\nmembers = ["alpha-pkg", "beta"]\n',
        "alpha-pkg/Cargo.toml": PACKAGE.format("alpha-pkg"),
        "alpha-pkg/src/lib.rs": "pub mod config;\n#[cfg(test)]\nmod tests {\n" + rust_fn("shared") + "}\n",
        "alpha-pkg/src/config/mod.rs": "#[cfg(test)]\nmod tests;\n",
        "alpha-pkg/src/config/tests.rs": rust_fn("shared")
        + "mod deeper {\n    #[test] fn shared() {}\n}\n#[test] #[ignore] fn skipped() {}\n"
        + rust_fn("failing"),
        "alpha-pkg/src/main.rs": IN_MOD.format(rust_fn("shared")),
        "alpha-pkg/src/bin/tool.rs": IN_MOD.format(rust_fn("shared")),
        "alpha-pkg/src/bin/multi/main.rs": IN_MOD.format(rust_fn("shared")),
        "alpha-pkg/tests/api.rs": rust_fn("shared")
        + "mod v1 {\n"
        + rust_fn("ok")
        + "}\nmod v2 {\n"
        + rust_fn("ok", attrs='#[test]\n#[ignore = "later"]\n')
        + "}\n",
        "alpha-pkg/tests/web/main.rs": rust_fn("shared"),
        "beta/Cargo.toml": PACKAGE.format("beta"),
        "beta/src/lib.rs": "pub mod config;\n",
        "beta/src/config/mod.rs": "#[cfg(test)]\nmod tests;\n",
        "beta/src/config/tests.rs": rust_fn("shared") + rust_fn("skipped"),
    }
    for name, text in {**files, **override}.items():
        write_file(repo, name, text)


@pytest.fixture
def crate(repo: Path) -> Path:
    """A repo with the rust pack's [trace] table (tests also in lib.rs, main.rs and src/bin), a spec, the report."""
    tests = [*PACK["trace"]["tests"], "**/src/lib.rs", "**/src/main.rs", "**/src/bin/**"]
    write_file(repo, ".masz/config.toml", f"[trace]\ntests = {json.dumps(tests)}\n")
    scenarios = [f"DEMO-001.{n} case {n}" for n in range(1, 13)]
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("DEMO-001", "Demo", *scenarios)))
    write_file(repo, ".masz/tmp/junit.xml", NEXTEST)
    return repo


def u4(root: Path, capsys: pytest.CaptureFixture[str], report: str = NEXTEST) -> list[tuple[str, str]]:
    write_file(root, ".masz/tmp/junit.xml", report)
    commit(root)
    main(["check", "--json", "--root", str(root), "--junit", str(root / ".masz/tmp/junit.xml")])
    payload = json.loads(capsys.readouterr().out)
    found = [(f["path"], f["message"]) for rule in payload["rules"] if rule["code"] == "U4" for f in rule["findings"]]
    return sorted(found)


def marked(sid: str, name: str = "shared", attrs: str = "#[test]\n") -> str:
    return rust_fn(name, sid, attrs)


def test_every_target_kind_matches_its_own_binary(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a passing test of the library, a binary or an integration test is reported missing or mismatched."""
    workspace(
        crate,
        **{
            "alpha-pkg/src/lib.rs": "pub mod config;\n#[cfg(test)]\nmod tests {\n" + marked("DEMO-001.1") + "}\n",
            "alpha-pkg/src/config/tests.rs": marked("DEMO-001.2") + "mod deeper {\n" + marked("DEMO-001.3") + "}\n",
            "alpha-pkg/src/main.rs": IN_MOD.format(marked("DEMO-001.4")),
            "alpha-pkg/src/bin/tool.rs": IN_MOD.format(marked("DEMO-001.5")),
            "alpha-pkg/src/bin/multi/main.rs": IN_MOD.format(marked("DEMO-001.6")),
            "alpha-pkg/tests/api.rs": marked("DEMO-001.7") + "mod v1 {\n" + marked("DEMO-001.8", "ok") + "}\n",
            "alpha-pkg/tests/web/main.rs": marked("DEMO-001.9"),
            "beta/src/config/tests.rs": marked("DEMO-001.10") + marked("DEMO-001.11", "skipped"),
        },
    )
    assert u4(crate, capsys) == []


def test_same_path_in_another_workspace_member_does_not_count(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an ignored test passes U4 on the result of the same-named test of another workspace member (review P1)"""
    workspace(crate, **{"alpha-pkg/src/config/tests.rs": marked("DEMO-001.1", "skipped")})
    assert [path for path, _ in u4(crate, capsys)] == ["alpha-pkg/src/config/tests.rs"]


def test_other_binary_target_does_not_count(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the main binary's test passes U4 on `tests::shared` of another binary target (review P1)"""
    workspace(crate, **{"alpha-pkg/src/main.rs": IN_MOD.format(marked("DEMO-001.1"))})
    report = NEXTEST.replace('<testcase name="tests::shared" classname="alpha-pkg::bin/alpha-pkg"/>', "")
    report = report.replace('<testcase name="tests::shared" classname="alpha-pkg::bin/multi"/>', "")
    assert [path for path, _ in u4(crate, capsys, report)] == ["alpha-pkg/src/main.rs"]


def test_inline_module_sibling_does_not_count(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an ignored test in `mod v2` passes U4 on the result of `v1::ok` (module prefix match) (review P1)"""
    v2 = marked("DEMO-001.1", "ok", '#[test]\n#[ignore = "later"]\n')
    workspace(crate, **{"alpha-pkg/tests/api.rs": "mod v1 {\n" + rust_fn("ok") + "}\nmod v2 {\n" + v2 + "}\n"})
    found = u4(crate, capsys)
    assert [path for path, _ in found] == ["alpha-pkg/tests/api.rs"]
    assert "ignored" in found[0][1]


def test_submodule_test_does_not_count_for_parent(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a missing test passes U4 on the same-named test in a nested module of its file (review P1)"""
    tests = marked("DEMO-001.1") + "mod deeper {\n    #[test] fn shared() {}\n}\n"
    workspace(crate, **{"alpha-pkg/src/config/tests.rs": tests})
    report = NEXTEST.replace('<testcase name="config::tests::shared" classname="alpha-pkg"/>', "")
    report = report.replace('<testcase name="config::tests::shared" classname="beta"/>', "")
    assert [path for path, _ in u4(crate, capsys, report)] == ["alpha-pkg/src/config/tests.rs"]


@pytest.mark.parametrize(
    "attrs",
    [
        "#[test] // slow\n#[ignore]\n",
        "#[test] #[ignore]\n",
        "#[test]\n#[ignore] // flaky\n",
        '#[tokio::test(\n    flavor = "multi_thread",\n)]\n#[ignore]\n',
        '#[test]\n#[should_panic(\n    expected = "x"\n)]\n#[ignore]\n',
    ],
)
def test_marker_of_unusual_test_is_not_given_to_previous_test(
    crate: Path, capsys: pytest.CaptureFixture[str], attrs: str
) -> None:
    """Defect: a test the definition pattern misses hands its marker to the passing test above it (review P1)"""
    workspace(crate, **{"alpha-pkg/tests/web/main.rs": rust_fn("shared") + marked("DEMO-001.1", "later", attrs)})
    assert [path for path, _ in u4(crate, capsys)] == ["alpha-pkg/tests/web/main.rs"]


def test_ignored_test_fails_even_when_run_with_ignored(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a statically ignored test covers a scenario because CI ran it with `--run-ignored all`."""
    workspace(crate, **{"beta/src/config/tests.rs": marked("DEMO-001.1", "skipped", "#[test]\n#[ignore]\n")})
    found = u4(crate, capsys)
    assert [path for path, _ in found] == ["beta/src/config/tests.rs"]
    assert "ignored" in found[0][1]


def test_test_without_package_is_reported(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a Rust test outside any Cargo package matches a case by name alone."""
    write_file(crate, "tests/web/main.rs", marked("DEMO-001.1"))
    workspace(crate)
    found = u4(crate, capsys)
    assert [path for path, _ in found] == ["tests/web/main.rs"]
    assert "Cargo.toml" in found[0][1]


def test_stan_shows_ignored_rust_test_as_not_passed(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `masz stan` reports a test as passed while `masz check` fails it in U4 (review P2)"""
    workspace(crate, **{"beta/src/config/tests.rs": marked("DEMO-001.1", "skipped", "#[test]\n#[ignore]\n")})
    commit(crate)
    main(["stan", "--json", "--root", str(crate), "--junit", str(crate / ".masz/tmp/junit.xml")])
    payload = json.dumps(json.loads(capsys.readouterr().out))
    assert '"passed"' not in payload
    assert '"skipped"' in payload


def test_marked_unit_tests_are_not_code_for_gates(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a unit test in `src/**/tests.rs` counts as code, so a gate cannot change together with its own test."""
    trace = PACK["trace"]
    write_file(
        repo,
        ".masz/config.toml",
        f"[trace]\ncode = {json.dumps(trace['code'])}\ntests = {json.dumps(trace['tests'])}\n",
    )
    write_file(repo, "src/config/tests.rs", rust_fn("shared"))
    base = commit(repo)

    def u9() -> list[str]:
        main(["check", "--json", "--root", str(repo), "--base", base, "--local"])
        payload = json.loads(capsys.readouterr().out)
        return [f["path"] for rule in payload["rules"] if rule["code"] == "U9" for f in rule["findings"]]

    write_file(repo, "src/config/tests.rs", marked("DEMO-001.1"))
    write_file(repo, "clippy.toml", "too-many-lines-threshold = 50\n")
    commit(repo)
    assert u9() == []
    write_file(repo, "src/lib.rs", "pub fn f() {}\n")
    commit(repo)
    assert u9() == ["clippy.toml"]


def test_base_without_value_uses_configured_default_branch(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `masz check --base` ignores [repo] default_branch, so open changes stay unmeasured on a `trunk` repo."""
    write_file(repo, ".masz/config.toml", '[repo]\ndefault_branch = "trunk"\n')
    write_file(repo, "openspec/changes/demo/proposal.md", "# Demo\n")
    git(repo, "update-ref", "refs/remotes/origin/trunk", commit(repo))
    main(["check", "--json", "--root", str(repo)])
    without = [r for r in json.loads(capsys.readouterr().out)["rules"] if r["code"] == "U5" and r["findings"]]
    main(["check", "--json", "--root", str(repo), "--base"])
    with_base = [r for r in json.loads(capsys.readouterr().out)["rules"] if r["code"] == "U5" and r["findings"]]
    assert without  # U5 cannot measure open changes without a base
    assert with_base == []


def test_missing_default_branch_names_the_config_key(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: on a `master` repo `--base` fails on origin/main without naming the config key (review P2)"""
    main(["check", "--json", "--root", str(repo), "--base"])
    messages = [f["message"] for rule in json.loads(capsys.readouterr().out)["rules"] for f in rule["findings"]]
    assert any("[repo] default_branch" in message for message in messages)


def report_with(*cases: str) -> str:
    rows = "".join(f'<testcase name="{name}" classname="alpha-pkg::web"/>' for name in cases)
    return NEXTEST.replace("</testsuites>", f'<testsuite name="extra">{rows}</testsuite></testsuites>')


@pytest.mark.parametrize(
    "web",
    [
        "#[cfg(unix)]\n#[test]\nfn twin() {}\n" + marked("DEMO-001.1", "twin", "#[cfg(windows)]\n#[test]\n"),
        '#[cfg(feature = "a")]\nmod sub {\n'
        + rust_fn("ok")
        + '}\n#[cfg(feature = "b")]\nmod sub {\n'
        + marked("DEMO-001.1", "ok")
        + "}\n",
    ],
)
def test_unmarked_twin_definition_makes_the_marker_ambiguous(
    crate: Path, capsys: pytest.CaptureFixture[str], web: str
) -> None:
    """Defect: a marked test that never runs passes U4 on an unmarked definition with the same name (review P1)."""
    workspace(crate, **{"alpha-pkg/tests/web/main.rs": web})
    found = u4(crate, capsys, report_with("twin", "sub::ok"))
    assert [path for path, _ in found] == ["alpha-pkg/tests/web/main.rs"]
    assert "ambiguous" in found[0][1]


def test_marked_test_in_macro_template_is_outside_any_test(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a marker in a `macro_rules!` template passes U4 on a real test of the same name (review P1)."""
    template = "macro_rules! cases {\n    () => {\n" + marked("DEMO-001.1", "shared") + "    };\n}\n"
    workspace(crate, **{"alpha-pkg/tests/web/main.rs": rust_fn("shared") + template})
    found = u4(crate, capsys)
    assert [path for path, _ in found] == ["alpha-pkg/tests/web/main.rs"]
    assert "no test function" in found[0][1]


def test_duplicate_ids_count_unmarked_definitions() -> None:
    """Defect: duplicate detection only sees marked tests, so an unmarked twin hides behind the marked one."""
    files = {
        "p/Cargo.toml": PACKAGE.format("p"),
        "p/tests/a.rs": "#[test]\nfn x() {}\n#[test]\nfn y() {}\n",
        "p/tests/b.rs": "mod m {\n#[test]\nfn x() {}\n}\n"
        + "#[cfg(unix)]\n#[test]\nfn x() {}\n#[cfg(windows)]\n#[test]\nfn x() {}\n",
    }
    cargo = CargoIndex(files, files.__getitem__)
    assert duplicated_definitions([(path, files[path]) for path in ("p/tests/a.rs", "p/tests/b.rs")], cargo) == {
        ("p::b", "x")
    }


def test_cfg_disabled_sibling_module_test_is_missing(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a cfg-disabled `v2::ok` passes U4 on `v1::ok` of the sibling module (review P3)."""
    v2 = marked("DEMO-001.1", "ok", "#[cfg(windows)]\n#[test]\n")
    workspace(crate, **{"alpha-pkg/tests/api.rs": "mod v1 {\n" + rust_fn("ok") + "}\nmod v2 {\n" + v2 + "}\n"})
    found = u4(crate, capsys)
    assert found == [("alpha-pkg/tests/api.rs", f"test ok ({MARK} DEMO-001.1) is not in the JUnit report")]


def test_explicit_target_replaces_auto_discovered_one() -> None:
    """Defect: `[[bin]] name = "server" path = "src/main.rs"` still expects the package-named binary (review P3)."""
    manifest = PACKAGE.format("app") + '[[bin]]\nname = "server"\npath = "src/main.rs"\n'
    manifest += '[[test]]\nname = "z_api"\npath = "tests/api.rs"\n'
    files = {"app/Cargo.toml": manifest, "app/src/main.rs": "", "app/tests/api.rs": "", "app/tests/web.rs": ""}
    cargo = CargoIndex(files, files.__getitem__)
    assert cargo.place("app/src/main.rs").binary == "app::bin/server"
    assert cargo.place("app/tests/api.rs").binary == "app::z_api"
    assert cargo.place("app/tests/web.rs").binary == "app::web"


def test_cfg_twin_after_fn_pointer_struct_is_ambiguous(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a `fn()` field before a #[cfg] twin hides the unmarked twin, so the marked one passes (round 3, P2)."""
    web = "struct Hooks {\n    on_event: fn(),\n}\n" + "#[cfg(unix)]\n#[test]\nfn twin() {}\n"
    web += marked("DEMO-001.1", "twin", "#[cfg(windows)]\n#[test]\n")
    workspace(crate, **{"alpha-pkg/tests/web/main.rs": web})
    found = u4(crate, capsys, report_with("twin"))
    assert [path for path, _ in found] == ["alpha-pkg/tests/web/main.rs"]
    assert "ambiguous" in found[0][1]
