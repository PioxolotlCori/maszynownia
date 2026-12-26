"""Godot language pack: GUT JUnit cases matched exactly to marked GDScript tests (U4, ADR 0018), pack globs, gates."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
from conftest import MARK, commit, requirement, spec, write_file

from maszynownia.cli import main

ROOT = Path(__file__).resolve().parents[1]
PACK = tomllib.loads((ROOT / "packs/godot/pack.toml").read_text(encoding="utf-8"))

# A real GUT 9.7.1 report from Godot 4.8 of the scripts written by `project()` below (times trimmed). The scripts
# that do not load (test_broken.gd) are not in it, and `test_empty` (no assertion) has neither <skipped> nor <failure>.
GUT = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites name="GutTests" failures="4" tests="10" >
  <testsuite name="tests/sub/test_genome.gd" tests="1" failures="0" skipped="0" >
      <testcase name="test_ok" assertions="1" status="pass" classname="tests/sub/test_genome.gd" >
      </testcase>
  </testsuite>
  <testsuite name="tests/test_genome.gd" tests="8" failures="4" skipped="1" >
      <testcase name="test_ok" assertions="1" status="pass" classname="tests/test_genome.gd" >
      </testcase>
      <testcase name="test_fail" assertions="1" status="fail" classname="tests/test_genome.gd" >
      <failure message="failed"><![CDATA[[1] expected to equal [2]:
            at line 10]]></failure></testcase>
      <testcase name="test_empty" assertions="0" status="no asserts" classname="tests/test_genome.gd" >
      </testcase>
      <testcase name="test_runtime_error" assertions="1" status="fail" classname="tests/test_genome.gd" >
      <failure message="failed"><![CDATA[Unexpected Errors:
      [1] <engine-2>Invalid access to property or key 'brak' on a base object of type 'Dictionary'.
            at line -1]]></failure></testcase>
      <testcase name="test_skipped" assertions="0" status="pending" classname="tests/test_genome.gd" >
      <skipped message="pending"><![CDATA[potem]]></skipped></testcase>
      <testcase name="test_param" assertions="2" status="pass" classname="tests/test_genome.gd" >
      </testcase>
  </testsuite>
  <testsuite name="tests/test_genome.gd.TestInner" tests="1" failures="0" skipped="0" >
      <testcase name="test_ok" assertions="1" status="pass" classname="tests/test_genome.gd.TestInner" >
      </testcase>
  </testsuite>
</testsuites>
"""
SID = "GEN-001.1"
SCRIPT = "tests/test_genome.gd"


def func(name: str, sid: str = "", params: str = "") -> str:
    marker = f"\t# {MARK} {sid}\n" if sid else ""
    return f"func {name}({params}) -> void:\n{marker}\tassert_true(true)\n\n\n"


def script(*parts: str) -> str:
    return "extends GutTest\n\n\n" + "".join(parts)


@pytest.fixture
def game(repo: Path) -> Path:
    """A repo with the godot pack's [trace] table, one Godot project at the root and a one-scenario spec."""
    trace = PACK["trace"]
    write_file(
        repo,
        ".masz/config.toml",
        f"[trace]\ncode = {json.dumps(trace['code'])}\ntests = {json.dumps(trace['tests'])}\n",
    )
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("GEN-001", "Genome", f"{SID} same creature")))
    write_file(repo, "project.godot", "config_version=5\n")
    return repo


def check(root: Path, capsys: pytest.CaptureFixture[str], report: str = GUT) -> list[tuple[str, str]]:
    """(rule, `path: message`) of the findings of U2-U4."""
    write_file(root, ".masz/tmp/junit.xml", report)
    commit(root)
    main(["check", "--json", "--root", str(root), "--junit", str(root / ".masz/tmp/junit.xml")])
    rules = json.loads(capsys.readouterr().out)["rules"]
    return [
        (rule["code"], f"{finding['path']}: {finding['message']}")
        for rule in rules
        if rule["code"] in ("U2", "U3", "U4")
        for finding in rule["findings"]
    ]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        (SCRIPT, script(func("test_ok", SID))),
        ("tests/sub/test_genome.gd", script(func("test_ok", SID))),
        (SCRIPT, script(f"# {MARK} {SID}\n@warning_ignore('unused_parameter')\n", func("test_param", params="p"))),
        (
            SCRIPT,
            script("func test_param(\n\tp: Array = use_parameters([\n\t\t1\n]),\n) -> void:\n", f"\t# {MARK} {SID}"),
        ),
        (
            SCRIPT,
            script(f"class TestInner:\n\textends GutTest\n\n\tfunc test_ok() -> void:\n\t\tpass # {MARK} {SID}\n"),
        ),
        (SCRIPT, script(func("test_ok", SID), "class TestB:\n\tfunc before_each() -> void:\n\t\tassert_true(true)\n")),
    ],
    ids=["function", "subdirectory", "above-annotation", "wrapped-parameters", "inner-class", "hook-elsewhere"],
)
def test_passed_case_covers_the_scenario(game: Path, capsys: pytest.CaptureFixture[str], path: str, text: str) -> None:
    """Defect: a passing GDScript test is reported missing, so the pack cannot be used at all."""
    write_file(game, path, text)
    assert check(game, capsys) == []


@pytest.mark.parametrize(
    ("name", "why"),
    [
        ("test_fail", "did not pass: failed"),
        ("test_runtime_error", "did not pass: failed"),
        ("test_skipped", "did not pass: skipped"),
        ("test_empty", "did not pass: no asserts"),
        ("test_o", "is not in the JUnit report"),
        ("test_ok_later", "is not in the JUnit report"),
    ],
)
def test_case_that_did_not_pass_is_red(game: Path, capsys: pytest.CaptureFixture[str], name: str, why: str) -> None:
    """Defect: a failed, pending, assertion-less or absent test covers a scenario (GUT exits 0 for most of these)."""
    write_file(game, SCRIPT, script(func("test_ok"), func(name, SID)))
    found = check(game, capsys)
    assert [rule for rule, _ in found] == ["U4"]
    assert why in found[0][1]


@pytest.mark.parametrize("hook", ["before_each", "after_each"])
@pytest.mark.parametrize("call", ["assert_true(true)", "if true: pass_test('x')", "self.fail_test('x')"])
def test_assertion_in_a_hook_is_red(game: Path, capsys: pytest.CaptureFixture[str], hook: str, call: str) -> None:
    """Defect: an empty test passes on the assertion of its hook (GUT on 4.8: assertions="1" status="pass")."""
    write_file(game, SCRIPT, script(f"func test_ok():\n\tpass # {MARK} {SID}\n\n\nfunc {hook}():\n\t{call}\n"))
    found = check(game, capsys)
    assert [rule for rule, _ in found] == ["U4"]
    assert f"`{hook}` as its own; move it into the test" in found[0][1]


def test_polish_test_name(game: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a name with Polish letters is cut at the first of them, so its test is reported missing."""
    name = "test_za\u017c\u00f3\u0142\u0107"
    write_file(game, SCRIPT, script(func(name, SID)))
    assert check(game, capsys, GUT.replace('"test_param"', f'"{name}"')) == []


def test_script_that_did_not_load_is_red(game: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: GUT ignores a script with a parse error and exits 0, and its scenario passes on a namesake's result."""
    write_file(game, SCRIPT, script(func("test_ok")))
    write_file(game, "tests/test_broken.gd", script(func("test_ok", SID), "var x = = 1\n"))
    assert check(game, capsys) == [
        ("U4", f"tests/test_broken.gd: test test_ok (spec: {SID}) is not in the JUnit report")
    ]


@pytest.mark.parametrize(
    "drop",
    ['classname="tests/test_genome.gd"', 'classname="tests/test_genome.gd.TestInner"'],
    ids=["script", "inner-class"],
)
def test_namesake_elsewhere_does_not_count(game: Path, capsys: pytest.CaptureFixture[str], drop: str) -> None:
    """Defect: a missing test passes on the same-named test of another directory, of the script or an inner class."""
    inner = "TestInner" in drop
    body = func("test_ok", "" if inner else SID)
    nested = "\t" + (func("test_ok", SID if inner else "").strip().replace("\n", "\n\t")) + "\n"
    write_file(game, SCRIPT, script(body, "class TestInner:\n\textends GutTest\n\n", nested))
    report = GUT.replace(f'name="test_ok" assertions="1" status="pass" {drop}', 'name="other" status="pass"')
    assert report != GUT
    assert [rule for rule, _ in check(game, capsys, report)] == ["U4"]


@pytest.mark.parametrize(
    "tail",
    [
        f"func _helper() -> void:\n\t# {MARK} {SID}\n\tpass\n",
        f"func before_each() -> void:\n\tpass # {MARK} {SID}\n",
        f"# {MARK} {SID}\n\n\nfunc test_fail() -> void:\n\tpass\n",
        f"# {MARK} {SID}\nclass Helper:\n\tvar x := 1\n",
    ],
    ids=["helper", "before-each", "detached-comment", "above-class"],
)
def test_marker_outside_a_test_is_not_given_to_the_test_above(
    game: Path, capsys: pytest.CaptureFixture[str], tail: str
) -> None:
    """Defect: the marker of a deleted test falls to the passing test above it."""
    write_file(game, SCRIPT, script(func("test_ok"), tail))
    found = check(game, capsys)
    assert [rule for rule, _ in found] == ["U4"]
    assert "in no test function" in found[0][1]


@pytest.mark.parametrize("quotes", ['"""', "'''", '"', "'"])
def test_text_in_a_string_is_neither_test_nor_marker(
    game: Path, capsys: pytest.CaptureFixture[str], quotes: str
) -> None:
    """Defect: a GDScript snippet in a multi-line string defines a test or carries a marker and proves a scenario."""
    snippet = f"\tvar code := {quotes}\nfunc test_ok():\n\t# {MARK} {SID}\n\tpass\n{quotes}\n\tassert_ne(code, '#')\n"
    write_file(game, SCRIPT, script("func test_ok() -> void:\n", snippet))
    assert [rule for rule, _ in check(game, capsys)] == ["U2"]


def test_string_and_brackets_do_not_end_the_test_body(game: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a line at column 0 inside a string, a bracket or a comment cuts the body, so a real test is red."""
    body = f'\tvar a := """\nx = "\n"""\n\tcall(\n1,\n)\n# note\n\t# {MARK} {SID}\n\tassert_true(true)\n'
    write_file(game, SCRIPT, script("func test_ok() -> void:\n", body, "\n\n", func("test_fail")))
    assert check(game, capsys) == []


def test_project_in_a_subdirectory(game: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: `res://` is read as the repo root, so tests of a game kept in a subdirectory are never found."""
    (game / "project.godot").unlink()
    write_file(game, "game/project.godot", "config_version=5\n")
    write_file(game, f"game/{SCRIPT}", script(func("test_ok", SID)))
    assert check(game, capsys) == []


def test_same_script_in_two_projects_is_ambiguous(game: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a report of one Godot project proves a scenario of another project with the same script path."""
    write_file(game, "other/project.godot", "config_version=5\n")
    write_file(game, f"other/{SCRIPT}", script(func("test_ok")))
    write_file(game, SCRIPT, script(func("test_ok", SID)))
    found = check(game, capsys)
    assert [rule for rule, _ in found] == ["U4"]
    assert "ambiguous" in found[0][1]


def test_script_outside_any_project(game: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a script Godot never runs is matched by its repo path alone."""
    (game / "project.godot").unlink()
    write_file(game, SCRIPT, script(func("test_ok", SID)))
    found = check(game, capsys)
    assert [rule for rule, _ in found] == ["U4"]
    assert "no Godot project" in found[0][1]


@pytest.mark.parametrize(("name", "result"), [("test_ok", "passed"), ("test_empty", "failed"), ("test_o", "missing")])
def test_stan_agrees_with_u4(game: Path, capsys: pytest.CaptureFixture[str], name: str, result: str) -> None:
    """Defect: `masz stan` shows a GDScript test as passed while `masz check` fails it."""
    write_file(game, SCRIPT, script(func(name, SID)))
    write_file(game, ".masz/tmp/junit.xml", GUT)
    commit(game)
    main(["stan", "--json", "--root", str(game), "--junit", str(game / ".masz/tmp/junit.xml")])
    assert f'"result": "{result}"' in json.dumps(json.loads(capsys.readouterr().out))


@pytest.mark.parametrize("code", [True, False], ids=["with-code", "alone"])
@pytest.mark.parametrize(
    ("gate", "blocks"),
    [
        ("g/.gutconfig.json", True),
        ("g/tests/gut_post_run.gd", True),
        ("g/addons/gut/gut.gd", True),
        ("g/override.cfg", False),
        ("gdlintrc", False),
        (".gdlintrc", False),
        ("gdformatrc", False),
    ],
)
def test_u9_godot_gates(game: Path, capsys: pytest.CaptureFixture[str], gate: str, blocks: bool, code: bool) -> None:
    """Defect: the test runner or lint config is loosened together with game code; or its own PR cannot pass U9."""
    base = commit(game)
    write_file(game, gate, "x\n")
    if code:
        write_file(game, "g/src/genome.gd", "x\n")
    commit(game)
    main(["check", "--json", "--root", str(game), "--base", base])
    rules = json.loads(capsys.readouterr().out)["rules"]
    u9 = next(rule for rule in rules if rule["code"] == "U9")
    assert {finding["path"] for finding in u9["findings"]} == ({gate} if code and blocks else set())
    assert [note.split(":", 1)[0] for note in u9["notes"]] == ([] if blocks else [f"U9 {gate}"])
