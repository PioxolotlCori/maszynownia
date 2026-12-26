"""GDScript markers and their GUT JUnit cases (ADR 0018, U4).

A marker in a `.gd` test file is a comment in the body of a test function, or directly above it (above its
annotations). The expected case is exact, as GUT writes it: `classname` = the script path relative to the directory of
the nearest `project.godot`, then `.` and the inner class, `name` = the function. GUT gives a test without an
assertion no `<skipped>` and no `<failure>`, only `status="no asserts"`, so a case passes only with `status="pass"`.
It also counts assertions of `before_each` and `after_each` as the test's own, so an empty test would pass: a marked
test whose class asserts in such a hook has a problem (a hook inherited from another file is not analysed).
A script that does not load is absent from the report, so its tests are missing.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from maszynownia.trace.junit import Case, Outcome
from maszynownia.trace.markers import MARKER, SPLIT, GodotExpect, Marker

PROJECT = "project.godot"
PASS, NO_ASSERTS = "pass", "no asserts"
OUTSIDE = "the marker is in no test function (a comment in the body of `func test_...` or directly above it)"
NO_PROJECT = f"is in no Godot project (no {PROJECT} in the directories above the file)"

# A comment or a string, whichever starts first; strings (also '...' and "...") may span lines.
_TOKEN = re.compile(
    r"""(?P<comment>\#[^\n]*)
    | \"{3}(?:\\.|[^\\])*?\"{3} | '{3}(?:\\.|[^\\])*?'{3}
    | "(?:\\.|[^"\\])*" | '(?:\\.|[^'\\])*'""",
    re.VERBOSE | re.DOTALL,
)
_DEF = re.compile(r"(?:@\w+(?:[ \t]*\([^()]*\))?[ \t]+)*(?:static[ \t]+)?(?P<kind>func|class)[ \t]+(?P<name>\w+)")
_HOOKS = ("before_each", "after_each")
_ASSERT = re.compile(r"\b(?:assert_\w+|pass_test|fail_test)[ \t]*\(")


@dataclass(frozen=True)
class _Line:
    start: int
    indent: int
    code: str  # without indentation, comments and string contents; empty = no code
    comment: bool  # nothing but a comment
    continued: bool  # starts inside brackets or a string, or after a trailing backslash


@dataclass(frozen=True)
class GodotTest:
    start: int  # offsets of the span that owns markers
    end: int
    classes: tuple[str, ...]
    name: str
    hook: str = ""  # the hook of the same class that asserts, if any


def is_godot(path: str) -> bool:
    return path.endswith(".gd")


def _lines(text: str) -> tuple[list[_Line], list[re.Match[str]]]:
    """The physical lines with comments and strings blanked, and the comments."""
    comments, inside = [], set()
    masked = list(text)
    for token in _TOKEN.finditer(text):
        for at in range(token.start(), token.end()):
            if text[at] == "\n":
                inside.add(at + 1)  # the next line starts inside this string
            else:
                masked[at] = " " if token["comment"] else "_"
        if token["comment"]:
            comments.append(token)
    owned = {text.rfind("\n", 0, token.start()) + 1 for token in comments}
    lines, offset, depth, backslash = [], 0, 0, False
    for raw in "".join(masked).split("\n"):
        code = raw.strip()
        indent = len(raw) - len(raw.lstrip()) if code else 0
        comment = not code and offset in owned
        if comment:
            indent = text.index("#", offset) - offset
        lines.append(_Line(offset, indent, code, comment, depth > 0 or backslash or offset in inside))
        depth = max(0, depth + sum(map(code.count, "([{")) - sum(map(code.count, ")]}")))
        backslash = code.endswith("\\")
        offset += len(raw) + 1
    return lines, comments


def _first(lines: list[_Line], at: int) -> int:
    """The first line of the annotations and comments directly above the definition in line `at`."""
    first = at
    while first > 0:
        above = lines[first - 1]
        if above.continued or above.indent != lines[at].indent or not (above.comment or above.code.startswith("@")):
            break
        first -= 1
    return first


def _end(lines: list[_Line], at: int, size: int) -> int:
    """Offset where the body of the definition in line `at` ends: its last line of code or deeper comment."""
    last = at
    for number in range(at + 1, len(lines)):
        line = lines[number]
        deeper = line.continued or line.indent > lines[at].indent
        if line.code and not deeper:
            break
        if deeper and (line.code or line.comment):
            last = number
    return lines[last + 1].start if last + 1 < len(lines) else size


def scan_tests(text: str) -> tuple[list[GodotTest], list[re.Match[str]]]:
    """Test functions (`func test_...`) with the inner classes around them, and all comments of the file."""
    lines, comments = _lines(text)
    tests: list[GodotTest] = []
    classes: list[tuple[int, str]] = []
    asserting: dict[tuple[str, ...], str] = {}  # class -> its hook with an assertion
    for at, line in enumerate(lines):
        if not line.code or line.continued:
            continue
        while classes and line.indent <= classes[-1][0]:
            classes.pop()
        found = _DEF.match(line.code)
        if found and found["kind"] == "class":
            classes.append((line.indent, found["name"]))
        elif found and found["name"].startswith(("test_", *_HOOKS)):
            names, end = tuple(name for _, name in classes), _end(lines, at, len(text))
            if found["name"].startswith("test_"):
                tests.append(GodotTest(lines[_first(lines, at)].start, end, names, found["name"]))
            elif found["name"] in _HOOKS and any(_ASSERT.search(row.code) for row in lines[at:] if row.start < end):
                asserting[names] = found["name"]
    return [replace(test, hook=asserting.get(test.classes, "")) for test in tests], comments


def _script(path: str, projects: set[str]) -> str | None:
    """The path GUT reports: relative to the nearest directory above with a project.godot."""
    for parent in PurePosixPath(path).parents:
        if str(parent) in projects:
            return str(PurePosixPath(path).relative_to(parent))
    return None


def _expect(script: str, test: GodotTest, twins: int) -> GodotExpect:
    classname = ".".join((script, *test.classes))
    problem = ""
    if twins > 1:
        problem = f"is ambiguous: another test definition is also `{classname}: {test.name}` (another project)"
    elif test.hook:
        problem = f"proves nothing: GUT counts the assertion in `{test.hook}` as its own; move it into the test"
    return GodotExpect(classname, test.name, problem)


def godot_markers(files: list[tuple[str, str]], repo_files: Iterable[str]) -> list[Marker]:
    """Markers of the GDScript test files, each with the exact case it expects."""
    projects = {str(PurePosixPath(path).parent) for path in repo_files if PurePosixPath(path).name == PROJECT}
    scanned = [(path, text, _script(path, projects), *scan_tests(text)) for path, text in files]
    owners = Counter(
        (".".join((script, *test.classes)), test.name) for _, _, script, tests, _ in scanned if script for test in tests
    )
    found: list[Marker] = []
    for path, text, script, tests, comments in scanned:
        for comment in comments:
            test = next((test for test in tests if test.start <= comment.start() < test.end), None)
            if test is None:
                expect = GodotExpect(problem=OUTSIDE)
            elif script is None:
                expect = GodotExpect(problem=NO_PROJECT)
            else:
                expect = _expect(script, test, owners[".".join((script, *test.classes)), test.name])
            line = text.count("\n", 0, comment.start()) + 1
            name = test.name if test else None
            for match in MARKER.finditer(comment.group()):
                found.extend(Marker(sid, path, line, name, godot=expect) for sid in SPLIT.split(match.group(1)))
    return found


def godot_cases(expect: GodotExpect, cases: list[Case]) -> list[Case]:
    """Cases with exactly the expected script, inner class and name; without `status="pass"` none of them passed."""
    found = [case for case in cases if case.classname == expect.classname and case.name == expect.name]
    return [
        replace(case, outcome=Outcome.FAILED) if case.outcome is Outcome.PASSED and case.status != PASS else case
        for case in found
    ]


def ended(case: Case) -> str:
    """How a GUT case ended, for the message: `no asserts` says more than `failed`."""
    return case.status if case.status == NO_ASSERTS else case.outcome.value
