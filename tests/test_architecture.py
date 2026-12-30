"""L7: the diagrams of the architecture file, the connections on them and the baseline of old gaps."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit, git, requirement, spec, write_file

from maszynownia.cli import main

# The default headings, escaped like in the code (the text of the documentation is Polish).
COMPONENTS = "Sk\u0142adniki"
FLOW = "Przep\u0142yw"
ON = "[architecture]\nenabled = true\n"

MANIFEST = """# manifest
name: shop
purpose: >
  Sells things: a lot of them.
tech: [Rust]
components:
- name: shop   # the only one
  role: |
    serves "pages"
connections:
  - id: db
    from: shop-api
    to: data/shop-db
    purpose: a plain value that goes on
      in the next line
    auth: {method: password, secrets: [A, B], note: "x, y: {z}"}
  - id: mail
    to: "ext:mailer"
  - {id: hub, to: 'host:hub-box'}
"""
NONE = "connections: []\n"


def chart(body: str) -> str:
    return f"```mermaid\n{body}\n```\n"


GOOD_CHART = 'flowchart LR\n  shop-api --> Db[("base in shop-db")]\n  subgraph mailer\n    hub-box\n  end'


def arch(components: str, flow: str = "sequenceDiagram\n  A->>B: hello") -> str:
    return f"# Architecture\n\n## {COMPONENTS}\n\n{components}\n## {FLOW} of an order\n\n{chart(flow)}"


def setup(repo: Path, doc: str | None, manifest: str | None = MANIFEST, config: str = ON) -> None:
    write_file(repo, ".masz/config.toml", config)
    if doc is not None:
        write_file(repo, "docs/arch.md", doc)
    if manifest is not None:
        write_file(repo, "service.app.yaml", manifest)


def check(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, dict[str, list[str]]]:
    """Exit code and, per rule with anything to say, `STATUS message` lines and notes."""
    code = main(["check", "--json", "--root", str(root), *args])
    payload = json.loads(capsys.readouterr().out)
    said = {
        rule["code"]: [f"{f['status']} {f['message']}" for f in rule["findings"]] + rule["notes"]
        for rule in payload["rules"]
    }
    return code, {name: lines for name, lines in said.items() if lines}


def missing_names(lines: list[str]) -> list[str]:
    return [line.split("`")[1] for line in lines if "connection end" in line]


def test_off_unless_turned_on(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a new rule turns every repo red on upgrade, or counts as passed where it never ran."""
    write_file(repo, "service.app.yaml", MANIFEST)
    assert check(repo, capsys) == (0, {})
    assert main(["check", "--json", "--root", str(repo)]) == 0
    assert "L7" not in [rule["code"] for rule in json.loads(capsys.readouterr().out)["rules"]]


def test_complete_diagrams_pass(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a documented service is red: subsections, frames, node IDs or the manifest are not read."""
    setup(repo, arch(f"### Inside\n\n{chart(GOOD_CHART)}"))
    assert check(repo, capsys) == (0, {})


def test_missing_file_and_diagrams(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a repo without the architecture file, or with prose instead of diagrams, passes."""
    setup(repo, None, manifest=NONE)
    code, said = check(repo, capsys)
    assert code == 1
    assert len(said["L7"]) == 3  # the file, the components diagram, the flow diagram
    arrowless = chart("flowchart LR\n  shop-db")  # an arrow would end the comment
    hidden = f"<!--\n{arrowless}-->\n````text\n{chart(GOOD_CHART)}````\n"
    elsewhere = f"## Other\n\n{chart(GOOD_CHART)}"
    doc = f"## {COMPONENTS}\n\n{hidden}{chart('sequenceDiagram')}{chart('flowchart LR')}"
    doc += f"\n{elsewhere}\n## {FLOW}\n\n{chart('pie')}{chart('sequenceDiagram\n  %% nothing')}{chart('graph TD')}"
    setup(repo, doc, manifest=NONE)
    code, said = check(repo, capsys)
    assert code == 1
    assert [line.split(" has no ")[1] for line in said["L7"]] == [
        "mermaid flowchart with a node",
        "mermaid flowchart or sequenceDiagram with content",
    ]


@pytest.mark.parametrize(
    "body",
    [
        "flowchart LR\n  A -->|shop-db mailer hub-box shop-api| B",
        'flowchart LR\n  A -- "shop-db mailer" --> B -. hub-box shop-api .-> C',
        'flowchart LR\n  %% shop-db mailer hub-box shop-api\n  A --> B\n  click A href "shop-db"',
        "flowchart LR\n  my-shop-db --> B[mailer-two hub-boxes xshop-api]",
        "flowchart LR\n  shop-db[a] --> mailer[b]\n  hub-box((c)) --> shop-api@{ label: d }",
        "flowchart LR\n  A[shop-db.internal mailer.example x.hub-box api.shop-api]",
        "flowchart LR\n  A shop-db@--> B mailer@--> C\n  A hub-box@--> B shop-api@--> C\n"
        "  shop-db@{ animate: true }\n  mailer@{ animate: true }\n  hub-box@{ animate: true }\n"
        "  shop-api@{ animate: true }",
    ],
    ids=["pipe-label", "text-link", "comment", "part-of-a-word", "hidden-id", "dotted-word", "edge-data"],
)
def test_names_only_count_on_nodes_and_frames(repo: Path, capsys: pytest.CaptureFixture[str], body: str) -> None:
    """Defect: a connection passes although no node shows it: a link label, a comment or a longer name matched."""
    setup(repo, arch(chart(body)))
    code, said = check(repo, capsys)
    assert code == 1
    assert missing_names(said["L7"]) == ["data/shop-db", "shop-api", "ext:mailer", "host:hub-box"]


def test_every_way_of_writing_a_node_is_read(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a name in a shape, frame title or styled node is not seen, so a correct diagram is red."""
    body = """---
title: x
---
%%{init: {"theme": "dark"}}%%
graph TD;
  classDef big fill:#f9f,stroke:#333; A(["SHOP-API<br/>in Rust"]):::big & B{{x}} ==> C((shop-db.));
  subgraph one [the mailer]
    direction TB
    D@{ shape: cyl, label: "hub-box" } <--> E[/in/] --- F>flag] ~~~ G[(store)]
  end
  style A fill:#f00
  e1@--> H
  linkStyle 0 stroke:red""".replace("  e1@--> H", "  G e1@--> H")
    setup(repo, arch(chart(body)))
    assert check(repo, capsys) == (0, {})


@pytest.mark.parametrize(
    "components",
    [
        chart("flowchar LR\n  A --> B"),
        chart("flowchart LR\n  A[open --> B"),
        chart("flowchart LR\n  A => B"),
        chart("flowchart LR\n  A[call (x)]"),
        f"```mermaid\n{GOOD_CHART}\n",
        f"<!-- {chart(GOOD_CHART)}",
        chart("flowchart LR\n  subgraph a\n  A"),
        chart("flowchart LR\n  A\n  end"),
        chart("flowchart LR\n  subgraph a\n  A\n  end --> x"),
        chart("flowchart LR A --> B"),
        chart("flowchart LR\n  A --> end"),
    ],
    ids=["type", "bracket", "link", "label", "fence", "comment", "open", "end", "after-end", "header", "end-node"],
)
def test_unreadable_diagram_is_unmeasured(repo: Path, capsys: pytest.CaptureFixture[str], components: str) -> None:
    """Defect: a block the rule cannot read counts as a diagram that is there, or as measured."""
    setup(repo, f"## {COMPONENTS}\n\n{components}", manifest=NONE)
    code, said = check(repo, capsys)
    assert code == 1
    assert said["L7"][0].startswith("UNMEASURED ")


@pytest.mark.parametrize(
    "manifest",
    [
        "name: x\n",
        "connections:\n",
        "connections: [\n",
        "base: &b\n  to: a\nconnections:\n  - *b\n",
        "connections:\n  - <<: *b\n",
        "connections:\n  - id: a\n\tto: b\n",
        "connections:\n  - to: [a]\n",
        "connections:\n  - just text\n",
        "connections: []\n---\nconnections: []\n",
        "connections: []\n  to: a\n",
        "connections:\n  - to: a: b\n",
        "connections:\n  - id: a\n",
        "connections:\n  - to:\n    from: a\n",
        'connections:\n  - to: ""\n',
        "connections:\n  - <<: {to: a}\n    to: b\n",
        "connections:\n  - {<<: {x: y}, to: a}\n",
        "connections:\n  - {to: a, from:b}\n",
        "connections: " + "[" * 5000 + "\n",
        "connections:\n  " + "- " * 5000 + "a\n",
    ],
)
def test_unreadable_manifest_is_unmeasured(repo: Path, capsys: pytest.CaptureFixture[str], manifest: str) -> None:
    """Defect: a manifest read wrong or in part gives an empty connection list, and the check passes."""
    setup(repo, arch(chart(GOOD_CHART)), manifest)
    code, said = check(repo, capsys)
    assert code == 1
    assert [line.split()[0] for line in said["L7"]] == ["UNMEASURED"]


@pytest.mark.parametrize("manifest", [NONE, "name: x\nconnections:\n# none yet\n  []\n"])
def test_nothing_to_connect(repo: Path, capsys: pytest.CaptureFixture[str], manifest: str) -> None:
    """Defect: a service without connections cannot pass."""
    setup(repo, arch(chart("flowchart LR\n  A")), manifest)
    assert check(repo, capsys) == (0, {})


def test_missing_connections_file_is_never_silent(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: deleting or mistyping the connections file switches the check off and everything stays green."""
    setup(repo, arch(chart(GOOD_CHART)), manifest=None)
    code, said = check(repo, capsys)
    assert code == 0
    assert said == {"L7": ["L7 service.app.yaml: no such file, connections are not checked"]}
    write_file(repo, ".masz/config.toml", ON + 'connections = "service.app.yaml"\n')
    assert check(repo, capsys)[1]["L7"][0].startswith("UNMEASURED ")
    setup(repo, None)
    base = commit(repo)
    (repo / "service.app.yaml").unlink()
    code, said = check(repo, capsys, "--base", base)
    assert code == 1
    assert said["L7"][0].startswith("ERROR the connections file of the base is gone")


def test_dropping_the_connections_key_does_not_lose_the_file(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a repo with its own manifest path removes the key and the file, and only notes remain."""
    setup(repo, arch(chart(GOOD_CHART)), manifest=None, config=ON + 'connections = "links.yaml"\n')
    write_file(repo, "links.yaml", MANIFEST)
    base = commit(repo)
    write_file(repo, ".masz/config.toml", ON)
    (repo / "links.yaml").unlink()
    code, said = check(repo, capsys, "--base", base)
    assert code == 1
    assert any(line.startswith("ERROR the connections file of the base is gone") for line in said["L7"])


def test_turning_off_fails_and_new_settings_are_noted(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a change switches the rule off, or points it elsewhere, and nobody sees it."""
    setup(repo, arch(chart(GOOD_CHART)))
    base = commit(repo)
    write_file(repo, ".masz/config.toml", ON + 'doc = "docs/arch/other.md"\nflow_heading = "Story"\n')
    write_file(repo, "docs/arch/other.md", arch(chart(GOOD_CHART)).replace(FLOW, "Story"))
    code, said = check(repo, capsys, "--base", base)
    assert code == 0
    assert [line.split("[architecture] ")[1].split()[0] for line in said["L7"]] == ["doc", "flow_heading"]
    for off in ("[architecture]\nenabled = false\n", ""):
        write_file(repo, ".masz/config.toml", off)
        code, said = check(repo, capsys, "--base", base)
        assert code == 1
        assert said["L7"] == ["ERROR [architecture] was on in the base and is turned off"]
    assert git(repo, "status", "--porcelain")


@pytest.mark.parametrize(
    "flow",
    ["flowchart LR\n  A[open --> B", "flowchart LR\n  subgraph a\n  A"],
    ids=["bracket", "frame"],
)
def test_flow_flowchart_is_read_too(repo: Path, capsys: pytest.CaptureFixture[str], flow: str) -> None:
    """Defect: a flow diagram that cannot be drawn counts, because only its first word was looked at."""
    setup(repo, arch(chart(GOOD_CHART), flow))
    code, said = check(repo, capsys)
    assert code == 1
    assert [line.split()[0] for line in said["L7"]] == ["UNMEASURED"]


def test_same_component_in_two_stacks_needs_the_stack(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: one node `db` satisfies both `a/db` and `b/db`, so one of the two connections is not shown."""
    manifest = "connections:\n- to: blue/db\n- to: green/db\n"
    setup(repo, arch(chart("flowchart LR\n  db")), manifest)
    code, said = check(repo, capsys)
    assert code == 1
    assert missing_names(said["L7"]) == ["blue/db", "green/db"]
    framed = 'flowchart LR\n  subgraph blue\n    subgraph inner\n      one["db"]\n    end\n  end\n  two["db of green"]'
    setup(repo, arch(chart(framed)), manifest)
    assert check(repo, capsys) == (0, {})
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    setup(repo, arch(chart("flowchart LR\n  x")), manifest)
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    assert baseline_keys(repo) == ["connection:blue/db", "connection:green/db"]


def test_backticks_in_a_line_do_not_open_a_block(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a line with inline code of three backticks swallows the rest of the file."""
    setup(repo, "```x``` is code\n\n" + arch(chart(GOOD_CHART)))
    assert check(repo, capsys) == (0, {})


def test_large_diagram_is_a_note(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a diagram nobody can read goes unnoticed, or its size alone blocks the merge."""
    nodes = " & ".join(f"N{number}" for number in range(16))
    setup(repo, arch(chart(f"flowchart LR\n  subgraph all\n  {nodes}\n  end\n  all --> N0")), manifest=NONE)
    code, said = check(repo, capsys)
    assert code == 0
    assert "has 16 nodes" in said["L7"][0]


def test_paths_and_headings_from_config(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the settings are ignored, or a mistyped value silently falls back to the default."""
    settings = 'doc = "docs\\\\arch\\\\map.md"\nconnections = "./links.yaml"\n'
    settings += 'components_heading = "Parts"\nflow_heading = "Story"\n'
    setup(repo, None, manifest=None, config=ON + settings)
    write_file(
        repo,
        "docs/arch/map.md",
        f"## Parts\n\n{chart('flowchart LR\n  A')}\nStory\n-----\n\n{chart('graph LR\n  A')}",
    )
    write_file(repo, "links.yaml", "connections:\n- to: a/elsewhere\n")
    code, said = check(repo, capsys)
    assert code == 1
    assert missing_names(said["L7"]) == ["a/elsewhere"]
    for bad in (
        'enabled = "yes"',
        'flow_heading = ""',
        "doc = 1",
        "docs = 'x'",
        'doc = "../x.md"',
        'connections = "/x"',
    ):
        write_file(repo, ".masz/config.toml", f"[architecture]\n{bad}\n")
        assert list(check(repo, capsys)[1]) == ["L0"]


def baseline_keys(repo: Path) -> list[str]:
    return [entry["key"] for entry in json.loads((repo / ".masz/baseline.json").read_text(encoding="utf-8"))]


def test_baseline_of_old_gaps_only_shrinks(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: old gaps cannot be listed when the rule is turned on, the list grows later, or keeps fixed entries."""
    write_file(repo, ".masz/config.toml", "")
    base = commit(repo)  # under the rules already, without L7
    partial = arch(chart("flowchart LR\n  shop-api --> shop-db"))
    setup(repo, partial)
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    capsys.readouterr()
    assert baseline_keys(repo) == ["connection:ext:mailer", "connection:host:hub-box"]
    code, said = check(repo, capsys, "--base", base)
    assert code == 0
    assert said == {
        "U0": ["U0 .masz/baseline.json: 2 old L7 gaps accepted into the baseline, because this diff turns the rule on"]
    }
    assert check(repo, capsys)[1]["U0"][0].startswith("UNMEASURED ")
    enabled = commit(repo)

    write_file(repo, "docs/arch.md", arch(chart("flowchart LR\n  shop-api --> shop-db & mailer")))
    code, said = check(repo, capsys, "--base", enabled)
    assert code == 1
    assert list(said) == ["U0"]
    assert "connection:ext:mailer is no longer violated; remove it" in said["U0"][0]
    assert "delete its entry from .masz/baseline.json" in said["U0"][0]

    write_file(repo, "docs/arch.md", arch(chart("flowchart LR\n  shop-api")))
    code, said = check(repo, capsys, "--base", enabled)
    assert missing_names(said["L7"]) == ["data/shop-db"]  # a new gap outside the list
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    capsys.readouterr()
    code, said = check(repo, capsys, "--base", enabled)
    assert code == 1
    assert said == {"U0": ["ERROR baseline grew: new entry L7 docs/arch.md connection:data/shop-db; fix it instead"]}


def test_unmeasured_is_never_baselined(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: an unreadable manifest is written into the baseline, or reported as old gaps being fixed."""
    setup(repo, arch(chart("flowchart LR\n  A")))
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    write_file(repo, "service.app.yaml", "connections: [\n")
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    assert baseline_keys(repo) == []
    write_file(repo, "service.app.yaml", MANIFEST)
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    write_file(repo, "service.app.yaml", "connections: [\n")
    capsys.readouterr()
    code, said = check(repo, capsys, "--base", "HEAD")
    assert code == 1
    assert [line.split()[0] for line in said["L7"]] == ["UNMEASURED"]
    assert not [line for line in said.get("U0", []) if "no longer violated" in line]


def test_turning_on_does_not_cover_new_trace_debt(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the exception for the newly turned-on rule lets a new U2 gap into the baseline with it."""
    write_file(repo, ".masz/config.toml", "")
    base = commit(repo)
    write_file(repo, "openspec/specs/auth/spec.md", spec(requirement("AUTH-001", "login", "AUTH-001.1 ok")))
    setup(repo, arch(chart("flowchart LR\n  shop-api")))
    assert main(["baseline", "--write", "--root", str(repo)]) == 0
    capsys.readouterr()
    code, said = check(repo, capsys, "--base", base)
    assert code == 1
    assert said["U0"][0].startswith("ERROR baseline grew: new entry U2 ")
    assert len(said["U0"]) == 2  # the U2 entry, and the note about the three L7 ones
    assert "3 old L7 gaps" in said["U0"][1]


def test_u0_reads_as_before_without_the_rule(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: repos that never turned L7 on see other U0 texts after the upgrade."""
    write_file(repo, ".masz/baseline.json", '[{"code": "U3", "path": "tests/t.py", "key": "AUTH-9.1"}]')
    said = check(repo, capsys, "--base", "HEAD")[1]["U0"]
    assert said[0] == "ERROR U3 tests/t.py AUTH-9.1 is no longer violated; remove it from the baseline"
    write_file(repo, ".masz/baseline.json", '[{"code": "U5", "path": "a", "key": "b"}]')
    assert check(repo, capsys)[1]["U0"][0].endswith("only U2, U3 may be in the baseline")
