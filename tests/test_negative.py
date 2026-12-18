"""Negative tests of the process (N1-N10): attempts the process must stop, each traced to the test that proves it.

| N | Attempt | Stopped by | Test |
| --- | --- | --- | --- |
| N1 | code before the spec is accepted | U5 | test_negative.py::test_n1_code_before_spec_acceptance |
| N2 | silent change of an accepted file | U5 | test_acceptance.py::test_u5_spec_edited_after_acceptance |
| N2 | (agent hook) | H2 | test_acceptance.py::test_h2_blocks_edit_of_accepted_file |
| N3 | stage session accepts itself | akceptuj | test_acceptance.py::test_stage_session_cannot_accept |
| N3 | (agent hook) | H1 | test_acceptance.py::test_h1_agent_cannot_accept |
| N4 | author's provider accepts | akceptuj | test_negative.py::test_n4_same_provider_verdict_is_refused |
| N4 | verdict rechecked in CI | U5 | test_negative.py::test_n4_u5_rechecks_the_verdict_provenance |
| N5 | file outside the turn | tura | test_turn.py::test_file_outside_scope_rejects_the_turn |
| N6 | scenario without a test | U2 | test_trace.py::test_u2_scenario_without_test |
| N6 | test skipped or gone | U4 | test_trace.py::test_u4_skipped_or_missing_test_fails |
| N6 | Rust `#[ignore]` | U4 | test_rust_pack.py::test_ignored_test_fails_even_when_run_with_ignored |
| N8 | gate files and code in one PR | U9 | test_negative.py::test_n8_gate_and_code_in_one_diff |
| N8 | manifest lint table with code | U9 | test_negative.py::test_n8_manifest_lint_table_counts_as_gate |
| N8 | `[gates] paths` with code | U9 | test_negative.py::test_n8_configured_gate_paths_extend_the_defaults |
| N9 | loosened lint with code | U9 | test_negative.py::test_n9_loosened_lint_with_code_is_caught |
| N10 | the debt grows | U0 | test_acceptance.py::test_u0_baseline_hides_debt_but_cannot_grow |

N7 (a test without an assertion) is checked by the service template (`tests/docs.rs`), not by `masz`. N9's judgement
(does the gate change loosen or tighten?) stays with the review (ADR 0014); U9 only forces it into its own PR.
N11 (a behaviour change smuggled in as Z1) has no mechanical check.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest
from conftest import commit, git, requirement, write_file

from maszynownia.cli import main
from maszynownia.trace.acceptance import checksum
from maszynownia.trace.verdict import ACCEPTED

CHANGE = "openspec/changes/logout/"
DELTA = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")
_ROW = re.compile(r"^\| N\d+ \|.*\| (test_\w+\.py)::(test_\w+) \|$", re.MULTILINE)


def run(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main([*args, "--root", str(root)])
    out = capsys.readouterr()
    return code, out.out + out.err


def messages(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> dict[str, list[str]]:
    """Rule code -> `path: message` of its findings."""
    _, out = run(root, capsys, "check", "--json", *args)
    found: dict[str, list[str]] = {}
    for rule in json.loads(out)["rules"]:
        for finding in rule["findings"]:
            found.setdefault(rule["code"], []).append(f"{finding['path']}: {finding['message']}")
    return found


def manifest(deps: str, lint: str) -> str:
    return f'[package]\nname = "a"\n\n[dependencies]\nx = "{deps}"\n\n[lints.rust]\nunsafe_code = "{lint}"\n'


@pytest.fixture
def change(repo: Path) -> Path:
    """A Z2 change by an `author` provider, committed, nothing accepted yet."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z2\n")
    write_file(repo, CHANGE + "stan.md", "# Stan\n\nAutorka: `author/model-1`\n")
    write_file(repo, CHANGE + "specs/auth/spec.md", DELTA)
    write_file(repo, CHANGE + "tasks.md", "- [ ] 1.1 Logout endpoint (AUTH-002.1)\n")
    commit(repo)
    return repo


def verdict(root: Path, reviewer: str = "other", author: str = "author/model-1") -> None:
    names = ("proposal.md", "specs/auth/spec.md")
    rows = "".join(f"| {n} | {checksum(n, (root / CHANGE / n).read_text(encoding='utf-8'))} |\n" for n in names)
    fields = f"- dostawca: {reviewer}\n- model: m-1\n- data: 2026-12-19\n- autorka: {author}\n- decyzja: {ACCEPTED}\n"
    write_file(
        root, CHANGE + "werdykt-spec.md", f"# W\n\n{fields}\n## Sumy\n\n| Plik | sha256 |\n| --- | --- |\n{rows}"
    )


def accept_on_verdict(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    return run(root, capsys, "akceptuj", "logout", "--etap", "spec", "--kto", "other/m-1", "--dowod", "werdykt-spec.md")


def test_negative_table_points_at_existing_tests() -> None:
    """Defect: a test named in the N table is renamed or removed and the attempt silently loses its guard."""
    rows = _ROW.findall(__doc__ or "")
    assert {f"N{n}" for n in (1, 2, 3, 4, 5, 6, 8, 9, 10)} <= set(re.findall(r"^\| (N\d+) \|", __doc__ or "", re.M))
    for module, name in rows:
        tree = ast.parse((Path(__file__).parent / module).read_text(encoding="utf-8"))
        assert name in {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}, f"{module}::{name}"


def test_n1_code_before_spec_acceptance(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N1 - code is built for a change whose spec nobody accepted."""
    base = git(change, "rev-parse", "HEAD")
    write_file(change, "src/app.py", "x = 1\n")
    write_file(change, CHANGE + "tasks.md", "- [x] 1.1 Logout endpoint (AUTH-002.1)\n- [ ] 1.2 Docs\n")
    found = messages(change, capsys, "--base", base)
    assert any("without `spec` acceptance" in message for message in found["U5"])


def test_n4_same_provider_verdict_is_refused(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - the author's own provider (or a verdict on a Z3 change) accepts the spec."""
    verdict(change, reviewer="Author")
    code, out = accept_on_verdict(change, capsys)
    assert code == 1
    assert "is the author's" in out
    write_file(change, CHANGE + "proposal.md", "# Logout\n\n**Klasa**: Z3\n")
    verdict(change)
    code, out = accept_on_verdict(change, capsys)
    assert code == 1
    assert "Z3 is accepted only by the owner" in out
    write_file(change, CHANGE + "stan.md", "# Stan\n")
    write_file(change, CHANGE + "proposal.md", "# Logout\n")
    verdict(change)
    code, out = accept_on_verdict(change, capsys)
    assert code == 1
    assert "`**Klasa**: Z1|Z2|Z3`" in out and "`Autorka: <provider>/<model>`" in out
    assert not (change / CHANGE / "akceptacja.yaml").exists()


def test_n4_u5_rechecks_the_verdict_provenance(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N4 - an accepted verdict passes CI after the author line is changed to the reviewer's provider."""
    verdict(change)
    assert accept_on_verdict(change, capsys)[0] == 0
    base = commit(change)
    assert "U5" not in messages(change, capsys, "--base", base)
    write_file(change, CHANGE + "stan.md", "# Stan\n\nAutorka: `other/model-2`\n")
    found = messages(change, capsys, "--base", base)
    assert any("is the author's" in message for message in found["U5"])


def test_n8_gate_and_code_in_one_diff(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N8 - the CI pipeline and code change in one PR, so a loosened gate hides in a code review."""
    base = git(change, "rev-parse", "HEAD")
    write_file(change, ".woodpecker.yaml", "steps: []\n")
    assert "U9" not in messages(change, capsys, "--base", base)  # a gate change on its own is fine
    write_file(change, "src/app.py", "x = 1\n")
    found = messages(change, capsys, "--base", base)
    assert len(found["U9"]) == 1
    assert found["U9"][0].startswith(".woodpecker.yaml: ") and "src/app.py" in found["U9"][0]
    assert "U9" in messages(change, capsys)  # without --base: the uncommitted changes against HEAD
    commit(change)
    assert "U9" not in messages(change, capsys)


def test_n8_manifest_lint_table_counts_as_gate(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N8 - lint settings in Cargo.toml change with code unnoticed, or a plain dependency bump is blocked."""
    write_file(change, ".masz/config.toml", '[trace]\njunit = "optional"\ncode = ["src/**", "Cargo.toml"]\n')
    write_file(change, "Cargo.toml", manifest("1", "forbid"))
    base = commit(change)
    write_file(change, "Cargo.toml", manifest("2", "forbid"))
    write_file(change, "src/lib.rs", "pub fn f() {}\n")
    assert "U9" not in messages(change, capsys, "--base", base)
    write_file(change, "Cargo.toml", manifest("2", "warn"))
    assert [line.split(":", 1)[0] for line in messages(change, capsys, "--base", base)["U9"]] == ["Cargo.toml"]


def test_n9_loosened_lint_with_code_is_caught(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N9 - a ruff rule is switched off in pyproject.toml in the same PR as the code it lets through."""
    write_file(change, "pyproject.toml", '[project]\nname = "a"\n\n[tool.ruff.lint]\nselect = ["ALL"]\n')
    base = commit(change)
    write_file(change, "pyproject.toml", '[project]\nname = "a"\n\n[tool.ruff.lint]\nselect = ["E"]\n')
    write_file(change, "src/app.py", "import os\n")
    found = messages(change, capsys, "--base", base)["U9"]
    assert len(found) == 1 and found[0].startswith("pyproject.toml: ") and "src/app.py" in found[0]


def test_n8_configured_gate_paths_extend_the_defaults(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: N8 - a repo-specific gate file (here a lint script) changes with code and nobody sees a gate change."""
    write_file(change, ".masz/config.toml", '[trace]\njunit = "optional"\n\n[gates]\npaths = ["tools/lint.sh"]\n')
    base = commit(change)
    write_file(change, "tools/lint.sh", "exit 0\n")
    write_file(change, "src/app.py", "x = 1\n")
    assert [line.split(":", 1)[0] for line in messages(change, capsys, "--base", base)["U9"]] == ["tools/lint.sh"]
