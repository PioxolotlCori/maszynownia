"""`masz wersje` (ADR 0016): pinned rule versions against the newest tags of the rule repositories."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages

from maszynownia.cli import main


@pytest.fixture
def rules(tmp_path: Path) -> Path:
    """A rule repository (like standards or maszynownia) with release tags v0.1.0 and v0.2.0."""
    root = tmp_path / "rules"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "test")
    for tag in ("v0.1.0", "v0.2.0"):
        write_file(root, "rules.md", f"{tag}\n")
        commit(root)
        git(root, "tag", tag)
    return root


def pin(repo: Path, url: Path | str, tag: str) -> None:
    write_file(repo, ".masz/wersje.toml", f'[rules]\nrepo = "{Path(url).as_posix()}"\ntag = "{tag}"\n')


def wersje(repo: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, list[dict[str, str]]]:
    code = main(["wersje", "--json", "--root", str(repo)])
    out = capsys.readouterr().out
    return code, json.loads(out)["pins"] if out else []


def test_newest_tag_is_clean(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a repo on the newest rules is reported dirty, so the marker is noise and gets ignored."""
    pin(repo, rules, "v0.2.0")
    code, pins = wersje(repo, capsys)
    assert (code, pins[0]["state"], pins[0]["newest"]) == (0, "clean", "v0.2.0")


def test_older_tag_is_dirty(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: new rules are released and the repo keeps passing on old ones without anyone seeing it."""
    pin(repo, rules, "v0.1.0")
    code, pins = wersje(repo, capsys)
    assert (code, pins[0]["state"], pins[0]["newest"]) == (3, "dirty", "v0.2.0")


def test_versions_compare_as_numbers(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: tags sort as text, v0.9.0 wins over v0.10.0 and a dirty repo looks clean."""
    for tag in ("v0.9.0", "v0.10.0"):
        git(rules, "tag", tag)
    pin(repo, rules, "v0.9.0")
    code, pins = wersje(repo, capsys)
    assert (code, pins[0]["newest"]) == (3, "v0.10.0")


def test_other_tags_are_not_releases(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a pre-release or a moving tag counts as the newest release and marks every repo dirty."""
    for tag in ("v1.0.0-rc1", "latest", "v01.0.0", "v0.2.00"):
        git(rules, "tag", tag)
    pin(repo, rules, "v0.2.0")
    assert wersje(repo, capsys)[0] == 0


@pytest.mark.parametrize("case", ["missing tag", "unreadable repo"])
def test_unmeasured_never_passes(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str], case: str) -> None:
    """Defect: the rule repository cannot be read (or lost the pinned tag) and the pin passes as clean."""
    if case == "missing tag":
        pin(repo, rules, "v0.3.0")
    else:
        pin(repo, rules.parent / "no-such-repo", "v0.1.0")
    code, pins = wersje(repo, capsys)
    assert (code, pins[0]["state"]) == (1, "unmeasured")


@pytest.mark.parametrize(
    "text",
    [
        "",
        '[rules]\nrepo = "x"\n',
        '[rules]\nrepo = "x"\ntag = "v1"\n',
        '[rules]\nrepo = "x"\ntag = "v1.0.0"\nref = "main"\n',
        '[rules]\nrepo = "--upload-pack=touch pwned"\ntag = "v1.0.0"\n',
        "not toml [",
    ],
)
def test_invalid_file_fails(repo: Path, capsys: pytest.CaptureFixture[str], text: str) -> None:
    """Defect: a typo in the pin file silently pins nothing and the repo never turns dirty."""
    write_file(repo, ".masz/wersje.toml", text)
    assert main(["wersje", "--root", str(repo)]) == 1
    assert "masz wersje:" in capsys.readouterr().err


def test_missing_file_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a repo without pins is reported as up to date."""
    assert main(["wersje", "--root", str(repo)]) == 1
    assert "not found" in capsys.readouterr().err


def test_pin_file_is_a_gate(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: a PR moves the repo to other rules and changes code too, so the bump is not reviewed alone."""
    write_file(repo, ".masz/config.toml", '[trace]\njunit = "optional"\n')
    write_file(repo, "src/app.py", "x = 1\n")
    pin(repo, rules, "v0.1.0")
    base = commit(repo)
    pin(repo, rules, "v0.2.0")
    write_file(repo, "src/app.py", "x = 2\n")
    found = messages(repo, capsys, "--base", base).get("U9", [])
    assert [line.split(":", 1)[0] for line in found] == [".masz/wersje.toml"]


def test_annotated_release_tag_counts(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: releases made with `git tag -a` (or `gh release`) are not seen, so a dirty repo looks clean."""
    git(rules, "tag", "-a", "v0.3.0", "-m", "release")
    pin(repo, rules, "v0.2.0")
    code, pins = wersje(repo, capsys)
    assert (code, pins[0]["newest"]) == (3, "v0.3.0")


def test_unmeasured_wins_over_dirty(repo: Path, rules: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: with several pins one unreadable repo hides behind another dirty one and CI shows only "dirty"."""
    gone = (rules.parent / "gone").as_posix()
    write_file(
        repo,
        ".masz/wersje.toml",
        f'[a]\nrepo = "{rules.as_posix()}"\ntag = "v0.1.0"\n\n[b]\nrepo = "{gone}"\ntag = "v0.1.0"\n',
    )
    code, pins = wersje(repo, capsys)
    assert (code, [p["state"] for p in pins]) == (1, ["dirty", "unmeasured"])


def test_usage_error_is_not_dirty(repo: Path, rules: Path) -> None:
    """Defect: a typo in the CI call exits like "dirty" and the step looks like a normal dirty repo."""
    pin(repo, rules, "v0.1.0")
    with pytest.raises(SystemExit) as exc:
        main(["wersje", "--no-such-flag", "--root", str(repo)])
    assert exc.value.code == 2
