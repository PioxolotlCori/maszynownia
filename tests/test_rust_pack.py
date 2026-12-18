"""Rust language pack: nextest JUnit names matched to marked tests (U4), the pack's test definition, default branch."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
from conftest import MARK, commit, git, requirement, spec, write_file

from maszynownia.cli import main
from maszynownia.trace.markers import markers_in

ROOT = Path(__file__).resolve().parents[1]
PACK = tomllib.loads((ROOT / "packs/rust/pack.toml").read_text(encoding="utf-8"))

# A real cargo-nextest 0.9 report (profile ci) of a crate with a library, src/main.rs, src/bin/tool.rs and
# tests/api.rs, trimmed to the attributes masz reads. `ignored_one` (#[ignore]) is not in the report at all.
NEXTEST = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites name="nextest-run" tests="7" failures="1">
  <testsuite name="demo-crate::api" tests="2">
    <testcase name="api_adds" classname="demo-crate::api"/>
    <testcase name="nested::deep" classname="demo-crate::api"/>
  </testsuite>
  <testsuite name="demo-crate" tests="3" failures="1">
    <testcase name="config::tests::default_port" classname="demo-crate"/>
    <testcase name="config::tests::failing_one" classname="demo-crate">
      <failure message="panicked at src/config/tests.rs:7:20" type="test failure with exit code 101"/>
    </testcase>
    <testcase name="tests::adds" classname="demo-crate"/>
  </testsuite>
  <testsuite name="demo-crate::bin/demo-crate" tests="1">
    <testcase name="tests::main_runs" classname="demo-crate::bin/demo-crate"/>
  </testsuite>
</testsuites>
"""

SCENARIOS = [f"DEMO-001.{n} case {n}" for n in range(1, 8)]


def rust_test(name: str, sid: str, attribute: str = "#[test]") -> str:
    return f"{attribute}\nfn {name}() {{\n    // Defect: x. {MARK} {sid}\n    assert!(true);\n}}\n"


def check(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> list[tuple[str, str, str]]:
    main(["check", "--json", "--root", str(root), *args])
    payload = json.loads(capsys.readouterr().out)
    return [(rule["code"], f["path"], f["message"]) for rule in payload["rules"] for f in rule["findings"]]


@pytest.fixture
def crate(repo: Path) -> Path:
    """A repo with the rust pack's [trace] table, a spec with seven scenarios and the nextest report."""
    trace = PACK["trace"]
    config = "[trace]\n" + "".join(f"{key} = {json.dumps(trace[key])}\n" for key in ("code", "tests"))
    config += f"test_def = ['''{trace['test_def'][0]}''']\n"
    write_file(repo, ".masz/config.toml", config)
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("DEMO-001", "Demo", *SCENARIOS)))
    write_file(repo, ".masz/tmp/junit.xml", NEXTEST)
    return repo


def u4(found: list[tuple[str, str, str]]) -> list[tuple[str, str]]:
    return sorted((path, message) for code, path, message in found if code == "U4")


def test_nextest_names_match_tests_by_module_path(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a passing Rust test is reported missing because nextest names it `config::tests::name`."""
    write_file(crate, "src/config/tests.rs", rust_test("default_port", "DEMO-001.1"))
    write_file(crate, "src/lib.rs", "#[cfg(test)]\nmod tests {\n" + rust_test("adds", "DEMO-001.2") + "}\n")
    write_file(crate, "src/main.rs", "#[cfg(test)]\nmod tests {\n" + rust_test("main_runs", "DEMO-001.3") + "}\n")
    api = rust_test("api_adds", "DEMO-001.4") + "mod nested {\n" + rust_test("deep", "DEMO-001.5") + "}\n"
    write_file(crate, "tests/api.rs", api)
    write_file(crate, "tests/other.rs", rust_test("x", "DEMO-001.6") + rust_test("y", "DEMO-001.7"))
    commit(crate)
    found = u4(check(crate, capsys, "--junit", str(crate / ".masz/tmp/junit.xml")))
    # only the two tests of tests/other.rs are missing: names alone must not match another binary's tests
    assert [path for path, _ in found] == ["tests/other.rs", "tests/other.rs"]
    assert all("not in the JUnit report" in message for _, message in found)


def test_nextest_failed_ignored_and_other_module_fail(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a failed, an ignored (absent) or a same-named test in another module counts as passed."""
    tests = rust_test("failing_one", "DEMO-001.1") + rust_test("ignored_one", "DEMO-001.2", "#[test]\n#[ignore]")
    write_file(crate, "src/config/tests.rs", tests)
    write_file(crate, "src/other/tests.rs", rust_test("default_port", "DEMO-001.3"))
    commit(crate)
    found = u4(check(crate, capsys, "--junit", str(crate / ".masz/tmp/junit.xml")))
    assert [path for path, _ in found] == ["src/config/tests.rs", "src/config/tests.rs", "src/other/tests.rs"]
    assert any("did not pass: failed" in message for _, message in found)


def test_same_test_in_library_and_binary_is_ambiguous(crate: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a module shared by the library and a binary passes on the other target's result."""
    shared = NEXTEST.replace(
        "</testsuites>",
        '<testsuite name="x"><testcase name="util::tests::shared" classname="demo-crate"/>'
        '<testcase name="util::tests::shared" classname="demo-crate::bin/demo-crate"/></testsuite></testsuites>',
    )
    write_file(crate, ".masz/tmp/junit.xml", shared)
    write_file(crate, "src/util/tests.rs", rust_test("shared", "DEMO-001.1"))
    commit(crate)
    found = u4(check(crate, capsys, "--junit", str(crate / ".masz/tmp/junit.xml")))
    assert len(found) == 1
    assert "ambiguous" in found[0][1]


def test_pack_test_definition_finds_async_and_attributed_tests() -> None:
    """Defect: markers in `#[tokio::test] async fn` tests or above the attribute belong to the wrong test."""
    text = (
        rust_test("first", "DEMO-001.1")
        + f'/// {MARK} DEMO-001.2\n#[tokio::test(flavor = "multi_thread")]\npub async fn second() {{}}\n'
        + "#[test]\n#[should_panic]\npub(crate) fn third() {\n    // "
        + MARK
        + " DEMO-001.3\n}\n"
    )
    found = {(m.sid, m.test) for m in markers_in("src/x/tests.rs", text, tuple(PACK["trace"]["test_def"]))}
    assert found == {("DEMO-001.1", "first"), ("DEMO-001.2", "second"), ("DEMO-001.3", "third")}


def test_base_without_value_uses_configured_default_branch(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `masz check --base` ignores [repo] default_branch, so open changes stay unmeasured on a `trunk` repo."""
    write_file(repo, ".masz/config.toml", '[repo]\ndefault_branch = "trunk"\n')
    write_file(repo, "openspec/changes/demo/proposal.md", "# Demo\n")
    git(repo, "update-ref", "refs/remotes/origin/trunk", commit(repo))
    without = [entry for entry in check(repo, capsys) if entry[0] == "U5"]
    with_base = [entry for entry in check(repo, capsys, "--base") if entry[0] == "U5"]
    assert without  # U5 cannot measure open changes without a base
    assert with_base == []
