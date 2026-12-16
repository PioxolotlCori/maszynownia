"""Data contract for consumers (ADR 0010): docs/reference/proces.json and `masz stan --json`."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from conftest import commit, requirement, write_file

from maszynownia.cli import main
from maszynownia.common.config import K3_DELEGABLE, K3_NEVER_DELEGABLE
from maszynownia.trace import STATUS_SCHEMA
from maszynownia.trace.acceptance import STAGES
from maszynownia.trace.status import CHANGE_STAGES

ROOT = Path(__file__).resolve().parents[1]
PROCESS = json.loads((ROOT / "docs/reference/proces.json").read_text(encoding="utf-8"))
CHANGE = "openspec/changes/logout/"
DELTA = "## ADDED Requirements\n\n" + requirement("AUTH-002", "Logout", "AUTH-002.1 Logout ends session")


def ids(items: list[dict[str, Any]], key: str = "id") -> list[str]:
    return [str(item[key]) for item in items]


def table_codes(adr: str, prefix: str) -> list[str]:
    """First-column codes (`| K1 |`) of the tables in an ADR."""
    (path,) = (ROOT / "docs/adr").glob(f"{adr}-*.md")
    found = re.findall(rf"^\| ({prefix}\d) \|", path.read_text(encoding="utf-8"), re.MULTILINE)
    return list(dict.fromkeys(found))


def adr_files() -> list[dict[str, str]]:
    entries = []
    for path in sorted((ROOT / "docs/adr").glob("[0-9][0-9][0-9][0-9]-*.md")):
        text = path.read_text(encoding="utf-8")
        status = re.search(r"^status: *(.+)$", text, re.MULTILINE)
        title = re.search(r"^# ADR \d{4}: *(.+)$", text, re.MULTILINE)
        assert status and title, path
        file = path.relative_to(ROOT).as_posix()
        entries.append({"number": path.name[:4], "file": file, "title": title[1], "status": status[1].strip()})
    return entries


def test_process_data_matches_repository() -> None:
    """Defect: proces.json drifts from the commands, agents, ADR and code, so consumers show a process that is gone."""
    assert PROCESS["schema"] == "masz-proces/1"
    assert sorted(ids(PROCESS["stages"])) == sorted(p.stem for p in (ROOT / "commands").glob("*.md"))
    assert all(stage["command"] == f"commands/{stage['id']}.md" for stage in PROCESS["stages"])
    agents = sorted(role["file"] for role in PROCESS["roles"] if role["file"])
    assert agents == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "agents").glob("*.md"))
    assert ids(PROCESS["acceptances"]) == list(STAGES)
    assert ids(PROCESS["change_stages"]) == list(CHANGE_STAGES)
    assert PROCESS["k3_delegation"]["delegable"] == list(K3_DELEGABLE)
    assert PROCESS["k3_delegation"]["never_delegable"] == list(K3_NEVER_DELEGABLE)
    assert ids(PROCESS["risk_classes"]) == table_codes("0007", "K")
    assert ids(PROCESS["decision_classes"]) == table_codes("0009", "D")
    (masz_check,) = (gate for gate in PROCESS["gates"] if gate["id"] == "masz-check")
    assert masz_check["rules"] == table_codes("0002", "[LU]")
    assert PROCESS["adr"] == adr_files()


def test_process_references_resolve() -> None:
    """Defect: a stage, gate or role in proces.json points at an ADR or role that does not exist."""
    known = set(ids(PROCESS["adr"], "number"))
    refs = [ref for stage in PROCESS["stages"] for ref in stage["adr"]]
    refs += [item["adr"] for key in ("acceptances", "evidence_chain", "gates") for item in PROCESS[key] if item["adr"]]
    refs.append(PROCESS["k3_delegation"]["adr"])
    assert set(refs) <= known
    roles = set(ids(PROCESS["roles"]))
    assert {who for stage in PROCESS["stages"] for who in stage["who"]} <= roles
    assert {stage["acceptance"] for stage in PROCESS["stages"]} - {None} == set(STAGES)


def stan(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any]]:
    code = main(["stan", "--json", "--root", str(root)])
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert payload["schema"] == STATUS_SCHEMA
    return code, payload


@pytest.fixture
def change(repo: Path) -> Path:
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, CHANGE + "proposal.md", "# Logout button\n\nWhy.\n")
    write_file(repo, CHANGE + "specs/auth/spec.md", DELTA)
    commit(repo)
    return repo


def test_stan_json_without_changes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a repo with nothing open gives no stable document, so a consumer cannot tell empty from broken."""
    code, payload = stan(repo, capsys)
    assert code == 0
    assert payload["changes"] == []
    assert payload["errors"] == []
    assert re.fullmatch(r"[0-9a-f]{40}", payload["head"])


def test_stan_json_change_without_acceptance(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an unaccepted change shows a stage, tasks or coverage the consumer would have to compute itself."""
    code, payload = stan(change, capsys)
    assert code == 0
    (state,) = payload["changes"]
    assert (state["id"], state["title"], state["stage"], state["stale"]) == ("logout", "Logout button", "draft", False)
    assert (state["acceptances"], state["acceptance_error"], state["tasks"]) == ({}, None, None)
    assert state["coverage"] == {"scenarios": 1, "with_test": 0, "passed": None}


def test_stan_json_stale_acceptance(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a spec changed after acceptance is still shown as accepted and current."""
    accept = [
        "akceptuj",
        "logout",
        "--etap",
        "spec",
        "--kto",
        "Owner",
        "--dowod",
        "1582896817035550832: „ok”, 2026-12-14",
    ]
    assert main([*accept, "--root", str(change)]) == 0
    capsys.readouterr()
    write_file(change, CHANGE + "proposal.md", "# Logout button\n\nWhy, rewritten.\n")
    write_file(change, CHANGE + "tasks.md", "- [x] 1.1 Endpoint (AUTH-002.1)\n- [ ] 1.2 Button\n")
    code, payload = stan(change, capsys)
    assert code == 0
    (state,) = payload["changes"]
    assert (state["stage"], state["stale"], state["tasks"]) == ("spec_accepted", True, {"done": 1, "total": 2})
    spec = state["acceptances"]["spec"]
    assert (spec["kto"], spec["current"], spec["problems"]) == (
        "Owner",
        False,
        ["proposal.md changed after acceptance"],
    )


def test_stan_json_broken_acceptance_is_data(change: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a broken akceptacja.yaml crashes `masz stan --json` instead of being reported in the data."""
    write_file(change, CHANGE + "akceptacja.yaml", "spec: [not, the, subset\n")
    code, payload = stan(change, capsys)
    assert code == 0
    (state,) = payload["changes"]
    assert (state["stage"], state["acceptances"]) == ("unreadable", {})
    assert state["acceptance_error"]


def test_stan_json_outside_repository(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: outside a git repo `masz stan --json` prints no JSON, so the consumer fails on parsing."""
    code, payload = stan(tmp_path, capsys)
    assert code == 1
    assert (payload["changes"], payload["head"]) == ([], None)
    assert payload["errors"]
