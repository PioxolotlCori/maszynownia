"""U9: a manifest that does not parse at the fork and at the base can be repaired only alone in its PR, and only with
the lint tables of the first parent of the commit that broke it on the main line; the rest stays as it was."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import commit, git, write_file
from process import messages, run

from maszynownia.common import open_repo
from maszynownia.trace.separation_repair import Repair, _repair

CONFIG = '[trace]\njunit = "optional"\ncode = ["**/src/**", "**/Cargo.toml", "**/pyproject.toml"]\n'
STRICT = '\n[workspace.lints.rust]\nunsafe_code = "forbid"\n'
LOOSE = STRICT.replace("forbid", "allow")
HEAD = '[workspace]\nmembers = ["crates/*"]\n\n[workspace.dependencies]\n'
DEPS = 'a = "1"\nserde = "1"\nz = "1"\n'
GOOD = HEAD + DEPS + STRICT
BROKEN = HEAD + DEPS.replace('serde = "1"\n', 'serde = "1"\nserde = "1"\n') + STRICT  # a key twice: not valid TOML
MEMBER = '[package]\nname = "a"\nversion = "0.1.0"\n'
PYPROJECT_GOOD = '[project]\nname = "x"\n\n[tool.ruff]\nline-length = 120\n'
PYPROJECT_BROKEN = PYPROJECT_GOOD.replace('name = "x"\n', 'name = "x"\nname = "x"\n')


def base_files(repo: Path, manifest: str | None = GOOD, name: str = "Cargo.toml") -> str:
    write_file(repo, ".masz/config.toml", CONFIG)
    write_file(repo, "crates/a/Cargo.toml", MEMBER)
    write_file(repo, "crates/a/src/lib.rs", "pub fn a() {}\n")
    write_file(repo, "README.md", "# x\\n")
    if manifest is not None:
        write_file(repo, name, manifest)
    return commit(repo)


def put(repo: Path, text: str, name: str = "Cargo.toml") -> str:
    write_file(repo, name, text)
    return commit(repo)


@pytest.fixture
def broken(repo: Path) -> str:
    """readable manifest, then the commit that breaks it; returns the broken commit (the fork and the base)."""
    base_files(repo)
    return put(repo, BROKEN)


def u9(root: Path, capsys: pytest.CaptureFixture[str], base: str, main: str | None = None) -> list[str]:
    """U9 findings for `--base`; `origin/main` (the default branch the rule reads) points to `main` or to the base."""
    git(root, "update-ref", "refs/remotes/origin/main", main or base)
    return [line.split(":", 1)[0] for line in messages(root, capsys, "--base", base).get("U9", [])]


def u9_message(root: Path, capsys: pytest.CaptureFixture[str], base: str, main: str | None = None) -> str:
    git(root, "update-ref", "refs/remotes/origin/main", main or base)
    return " ".join(messages(root, capsys, "--base", base).get("U9", []))


def notes(root: Path, capsys: pytest.CaptureFixture[str], base: str) -> list[str]:
    _, out = run(root, capsys, "check", "--json", "--base", base)
    return [note for rule in json.loads(out)["rules"] if rule["code"] == "U9" for note in rule["notes"]]


def merge_in(repo: Path, branch: str, text: str | None = None) -> str:
    """`git merge --no-ff` of `branch`; with `text` the result is written into Cargo.toml before the commit."""
    git(repo, "merge", "-q", "--no-ff", "--no-commit", branch)
    if text is not None:
        write_file(repo, "Cargo.toml", text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"merge {branch}")
    return git(repo, "rev-parse", "HEAD")


def test_the_incident_two_merged_prs_and_a_repair_alone_pass_with_a_note(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a key repeated by merging two PRs breaks the manifest of the default branch, and no PR can repair it."""
    start = HEAD + 'a = "1"\nz = "1"\n' + STRICT
    base_files(repo, start)
    git(repo, "checkout", "-q", "-b", "pr1")
    put(repo, HEAD + 'a = "1"\nserde = "1"\nz = "1"\n' + STRICT)
    git(repo, "checkout", "-q", "master")
    git(repo, "checkout", "-q", "-b", "pr2")
    put(repo, HEAD + 'a = "1"\nz = "1"\nserde = "1"\n' + STRICT)
    git(repo, "checkout", "-q", "master")
    merge_in(repo, "pr1")
    base = merge_in(repo, "pr2")
    git(repo, "checkout", "-q", "-b", "fix")
    write_file(repo, "Cargo.toml", HEAD + 'a = "1"\nserde = "1"\nz = "1"\n' + STRICT)
    assert u9(repo, capsys, base) == []
    found = notes(repo, capsys, base)
    assert len(found) == 1 and "Cargo.toml" in found[0] and "Z3" in found[0]


def test_a_repair_with_a_changed_dependency_alone_passes(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the lint tables are equal but a dependency changed in the repair, and it is refused for that."""
    write_file(repo, "Cargo.toml", GOOD.replace('serde = "1"', 'serde = "2"'))
    assert u9(repo, capsys, broken) == []


@pytest.mark.parametrize(("name", "text"), [("crates/a/src/lib.rs", "pub fn b() {}\n"), ("README.md", "# changed\n")])
def test_a_repair_with_any_other_file_is_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str], name: str, text: str
) -> None:
    """Defect: a repair carries code or a README along, and the PR is no longer a gate PR that is reviewed alone."""
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, name, text)
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_repair_with_other_lints_than_before_the_break_is_refused_and_says_what_to_do(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the repair is a way to loosen a lint that nobody can compare with anything."""
    write_file(repo, "Cargo.toml", GOOD.replace(STRICT, LOOSE))
    assert u9(repo, capsys, broken) == ["Cargo.toml"]
    assert "commit before it broke" in u9_message(repo, capsys, broken)
    assert notes(repo, capsys, broken) == []
    write_file(repo, "Cargo.toml", GOOD.replace(STRICT, ""))
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_loose_lints_that_came_in_through_a_merge_cannot_be_kept_by_the_repair(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a PR loosens the lints in an intermediate commit and breaks the file, is merged with --no-ff, and the
    repair keeps the loose lints because some commit of that PR had them; the lints of the first parent (the main
    before the merge) are the only ones that count."""
    base_files(repo)
    git(repo, "checkout", "-q", "-b", "q")
    put(repo, GOOD.replace(STRICT, LOOSE))
    put(repo, BROKEN.replace(STRICT, LOOSE))
    git(repo, "checkout", "-q", "master")
    base = merge_in(repo, "q")
    git(repo, "checkout", "-q", "-b", "fix")
    write_file(repo, "Cargo.toml", GOOD.replace(STRICT, LOOSE))
    assert u9(repo, capsys, base) == ["Cargo.toml"]
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == []


def test_tables_of_two_parents_are_not_mixed(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: each table of the repair equals some parent of the merge, but not all of them one parent."""
    both = HEAD + DEPS + STRICT + '\n[lints.rust]\nunsafe_code = "forbid"\n'
    base_files(repo, both)
    git(repo, "checkout", "-q", "-b", "side")
    put(repo, both.replace(STRICT, LOOSE))
    git(repo, "checkout", "-q", "master")
    base = merge_in(repo, "side", BROKEN + '\n[lints.rust]\nunsafe_code = "forbid"\n')
    git(repo, "checkout", "-q", "-b", "fix")
    write_file(repo, "Cargo.toml", both.replace(STRICT, LOOSE))  # workspace lints from the side, member lints as before
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_an_old_branch_merged_into_a_main_that_is_already_broken_cannot_bring_its_lints(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the lints that entered through the merge, while the file did not parse, are taken as approved."""
    base_files(repo)
    git(repo, "checkout", "-q", "-b", "old")
    put(repo, GOOD.replace(STRICT, LOOSE))
    git(repo, "checkout", "-q", "master")
    put(repo, BROKEN)
    base = merge_in(repo, "old", BROKEN.replace(STRICT, LOOSE))
    git(repo, "checkout", "-q", "-b", "fix")
    write_file(repo, "Cargo.toml", GOOD.replace(STRICT, LOOSE))
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_an_old_fork_point_and_a_newer_break_must_agree(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the branch forked at an earlier incident and passes against that one while the base has broken again
    after a repair with other lints."""
    base_files(repo)
    old = put(repo, BROKEN)
    put(repo, GOOD.replace(STRICT, LOOSE))
    base = put(repo, BROKEN.replace(STRICT, LOOSE))
    git(repo, "checkout", "-q", "-b", "fix", old)
    for text in (GOOD, GOOD.replace(STRICT, LOOSE)):
        write_file(repo, "Cargo.toml", text)
        assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_the_fork_and_the_base_that_agree_pass(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the base moved on (another file changed) and a repair from the older fork point is refused."""
    base_files(repo)
    fork = put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "other")
    write_file(repo, "README.md", "# new\n")
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "fix", fork)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == []


@pytest.mark.parametrize("case", ["created-broken", "moved", "only-non-utf8-parent"])
def test_a_break_without_a_readable_first_parent_is_refused(
    repo: Path, capsys: pytest.CaptureFixture[str], case: str
) -> None:
    """Defect: a manifest created broken, moved while broken, or whose parent is not UTF-8 has an 'ancestor'."""
    if case == "created-broken":
        base_files(repo, BROKEN)
        base, name = git(repo, "rev-parse", "HEAD"), "Cargo.toml"
    elif case == "moved":
        base_files(repo, None)
        write_file(repo, "old/Cargo.toml", GOOD)
        commit(repo)
        (repo / "old" / "Cargo.toml").unlink()
        write_file(repo, "new/Cargo.toml", BROKEN)
        base, name = commit(repo), "new/Cargo.toml"
    else:
        base_files(repo, None)
        (repo / "Cargo.toml").write_bytes(b'serde = "\xff"\n')
        commit(repo)
        base, name = put(repo, BROKEN), "Cargo.toml"
    write_file(repo, name, GOOD)
    assert u9(repo, capsys, base) == [name]


def test_an_empty_manifest_before_the_break_is_a_readable_ancestor(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: an empty valid manifest is taken for a missing file (or the other way round)."""
    base_files(repo, "")
    base = put(repo, "[package]\nname = 'a'\nname = 'a'\n")
    write_file(repo, "Cargo.toml", "[package]\nname = 'a'\n")
    assert u9(repo, capsys, base) == []
    write_file(repo, "Cargo.toml", "[package]\nname = 'a'\n[lints.rust]\nunsafe_code = 'allow'\n")
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_repair_of_a_pyproject_follows_the_same_rule(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the repair is checked only for `Cargo.toml`; `[tool.ruff]` and `[tool.mypy]` are lints too."""
    base_files(repo, PYPROJECT_GOOD, "pyproject.toml")
    base = put(repo, PYPROJECT_BROKEN, "pyproject.toml")
    write_file(repo, "pyproject.toml", PYPROJECT_GOOD)
    assert u9(repo, capsys, base) == []
    write_file(repo, "pyproject.toml", PYPROJECT_GOOD.replace("120", "500"))
    assert u9(repo, capsys, base) == ["pyproject.toml"]


def test_several_manifests_broken_by_one_commit_are_repaired_together(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: two manifests broken by the same merge need two PRs, and the first cannot pass."""
    base_files(repo)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + MEMBER.splitlines()[0] + "\n")
    base = put(repo, BROKEN)
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "crates/a/Cargo.toml", MEMBER)
    assert u9(repo, capsys, base) == []
    assert len(notes(repo, capsys, base)) == 2


def test_a_manifest_that_is_still_unreadable_after_the_change_is_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: any change of an unreadable manifest passes, also one that leaves it unreadable."""
    write_file(repo, "Cargo.toml", BROKEN + "\n[\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_a_break_further_back_than_the_limit_is_not_searched(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the search of the history has no limit and costs a run through all of it."""
    base_files(repo)
    base = put(repo, BROKEN)
    for number in range(52):
        base = put(repo, BROKEN + f"# {number}\n")
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_the_manifest_missing_at_the_fork_is_not_a_repair(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the fork has no manifest and the base a broken one; the branch brings a new one with its own lints."""
    fork = base_files(repo, None)
    git(repo, "checkout", "-q", "-b", "main2")
    base = put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "branch", fork)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_the_manifest_removed_at_the_base_is_not_a_repair(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Defect: the fork has the broken manifest, the base removed it, and the branch brings one back as a 'repair'."""
    base_files(repo)
    fork = put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "main2")
    (repo / "Cargo.toml").unlink()
    base = commit(repo)
    git(repo, "checkout", "-q", "-b", "branch", fork)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_manifest_readable_at_the_base_or_at_the_fork_is_judged_as_before(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a PR is judged as a repair, or a readable manifest is refused, when only one of the two versions is
    broken. Fork broken and base readable (main was repaired meanwhile): refused. Fork readable and base broken: the PR
    changes a dependency of a readable manifest, an ordinary change that passes without a note. (The check that the
    fork and the base are both broken is also made by the search from the fork, so removing one of the two changes
    nothing here.)"""
    good = base_files(repo)
    broken_commit = put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "fixed")
    fixed = put(repo, GOOD)
    git(repo, "checkout", "-q", "-b", "branch", broken_commit)  # fork broken, base readable
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, fixed) == ["Cargo.toml"]
    git(repo, "checkout", "-q", "-f", "-b", "other", good)  # fork readable, base broken
    write_file(repo, "Cargo.toml", GOOD.replace('serde = "1"', 'serde = "3"'))
    assert u9(repo, capsys, broken_commit) == []
    assert notes(repo, capsys, broken_commit) == []


def test_a_manifest_that_is_not_utf8_now_or_at_the_base_is_not_a_repair(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: bytes outside UTF-8 hide what the manifest says, in the new version or in the base."""
    (repo / "Cargo.toml").write_bytes(GOOD.encode() + b"# \xff\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]
    (repo / "Cargo.toml").write_bytes(b'serde = "\xff"\nserde = 1\n')
    base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == ["Cargo.toml"]


def test_a_deleted_manifest_or_one_replaced_by_a_directory_is_not_a_repair(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: removing the broken manifest (or turning it into a directory) passes as a repair."""
    (repo / "Cargo.toml").unlink()
    assert u9(repo, capsys, broken) == ["Cargo.toml"]
    write_file(repo, "Cargo.toml/inner.txt", "x\n")
    assert u9(repo, capsys, broken) == ["Cargo.toml"]


def test_a_symlinked_manifest_or_directory_is_not_a_repair(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Defect: a symlink in place of the manifest, or on the way to it, hides what the file says. The checkout may not
    create symlinks, so the file system answer is simulated for that path."""
    base_files(repo)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + MEMBER.splitlines()[0] + "\n")
    broken_commit = commit(repo)
    write_file(repo, "crates/a/Cargo.toml", MEMBER)
    opened = open_repo(repo)
    context = Repair((broken_commit, broken_commit), (broken_commit, {broken_commit}))
    path = "crates/a/Cargo.toml"
    real = Path.is_symlink
    for linked in (repo / path, repo / "crates"):
        monkeypatch.setattr(Path, "is_symlink", lambda self, linked=linked: self == linked or real(self))
        assert not _repair(opened, context, path)
    monkeypatch.setattr(Path, "is_symlink", real)
    assert _repair(opened, context, path)


def test_a_gate_manifest_by_glob_changed_with_a_repair_is_still_refused(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest named in `[gates] paths` changes in the same PR as the repair and is lost in it."""
    write_file(repo, ".masz/config.toml", CONFIG + '\n[gates]\npaths = ["crates/a/Cargo.toml"]\n')
    base = commit(repo)
    write_file(repo, "Cargo.toml", GOOD)
    write_file(repo, "crates/a/Cargo.toml", MEMBER + "# a change\n")
    assert u9(repo, capsys, base) == ["Cargo.toml", "crates/a/Cargo.toml"]


def test_a_new_manifest_with_its_own_lints_alone_is_still_a_gate(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a manifest that did not exist is taken for a repair (only the manifest changes in this PR)."""
    write_file(repo, "crates/b/Cargo.toml", MEMBER.replace('"a"', '"b"') + '\n[lints.clippy]\nunwrap_used = "allow"\n')
    assert u9(repo, capsys, broken) == ["crates/b/Cargo.toml"]


def test_a_fork_point_off_the_main_line_is_refused_with_the_base_the_ci_gives(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a PR F with an intermediate commit that loosens the lints and a last one that restores the broken bytes
    is merged with --no-ff; a repair branch cut from F's last commit has that commit as the merge base (what CI passes
    as `--base`), which is not on the main line, and its 'commit before the break' is the loose one."""
    base_files(repo)
    put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "f")
    put(repo, GOOD.replace(STRICT, LOOSE))
    f2 = put(repo, BROKEN)
    git(repo, "checkout", "-q", "master")
    tip = merge_in(repo, "f")
    git(repo, "checkout", "-q", "-b", "fix", f2)
    for text in (GOOD.replace(STRICT, LOOSE), GOOD):
        write_file(repo, "Cargo.toml", text)
        assert u9(repo, capsys, f2, tip) == ["Cargo.toml"]
    assert "first-parent line" in u9_message(repo, capsys, f2, tip)


def test_without_the_default_branch_ref_the_repair_is_refused_and_says_so(
    repo: Path, broken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the main line cannot be read (no `origin/main`) and the repair passes on the fork point alone."""
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, broken) == []
    git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    found = messages(repo, capsys, "--base", broken).get("U9", [])
    assert [line.split(":", 1)[0] for line in found] == ["Cargo.toml"]
    assert "origin/main" in " ".join(found)


def test_a_parallel_pr_cut_before_the_lints_were_tightened_does_not_block_the_repair(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: the second parent of the merge that broke the file has the old, loose lints (the PR was cut before they
    were tightened on main), and the repair with the tight lints of main is refused like the incident."""
    start = HEAD + 'a = "1"\nz = "1"\n'
    base_files(repo, start + LOOSE)
    git(repo, "checkout", "-q", "-b", "parallel")
    put(repo, start + 'serde = "1"\n' + LOOSE)
    git(repo, "checkout", "-q", "master")
    put(repo, HEAD + 'serde = "1"\na = "1"\nz = "1"\n' + STRICT)  # the same dependency, and the tightened lints
    base = merge_in(repo, "parallel")  # both added `serde`, at different places: a key twice, the strict lints of main
    git(repo, "checkout", "-q", "-b", "fix")
    write_file(repo, "Cargo.toml", HEAD + 'serde = "1"\na = "1"\nz = "1"\n' + STRICT)
    assert u9(repo, capsys, base) == []


def test_a_pr_that_changed_the_lints_and_was_merged_just_before_the_break_does_not_block_the_repair(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a merged PR tightened the lints (it passed U9 and the review of the gate), the file broke in the next
    commit, and the repair with the tightened lints is refused because the commit before changed them."""
    base_files(repo, GOOD.replace(STRICT, LOOSE))
    git(repo, "checkout", "-q", "-b", "tighten")
    put(repo, GOOD)
    git(repo, "checkout", "-q", "master")
    merge_in(repo, "tighten")
    base = put(repo, BROKEN)
    write_file(repo, "Cargo.toml", GOOD)
    assert u9(repo, capsys, base) == []


def test_a_pr_cut_from_an_old_break_cannot_undo_a_tightening_made_after_the_repair(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: main broke (B1), was repaired (R1) and its lints were tightened (G1); a PR cut from B1 'repairs' the
    duplicate with the lints before B1, and merging it into G1 without a conflict removes the tightening. The default
    branch is readable now, so there is nothing to repair."""
    base_files(repo, GOOD.replace(STRICT, LOOSE))
    b1 = put(repo, BROKEN.replace(STRICT, LOOSE))
    put(repo, GOOD.replace(STRICT, LOOSE))
    g1 = put(repo, GOOD)
    git(repo, "checkout", "-q", "-b", "old", b1)
    write_file(repo, "Cargo.toml", GOOD.replace(STRICT, LOOSE))
    assert u9(repo, capsys, b1, g1) == ["Cargo.toml"]
    assert notes(repo, capsys, b1) == []


@pytest.mark.parametrize("how", ["merge-commit", "squash"])
def test_the_run_after_the_merge_of_a_repair_passes_with_the_head_as_the_new_tip(
    repo: Path, capsys: pytest.CaptureFixture[str], how: str
) -> None:
    """Defect: CI runs on main after the push with `--base` = the previous tip; HEAD is the merged repair and
    origin/main points to it, so main looks readable and the repair commit itself fails U9."""
    base_files(repo)
    before = put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "fix")
    put(repo, GOOD)
    git(repo, "checkout", "-q", "master")
    if how == "merge-commit":
        head = merge_in(repo, "fix")
    else:
        git(repo, "merge", "-q", "--squash", "fix")
        git(repo, "commit", "-q", "-m", "squash fix")
        head = git(repo, "rev-parse", "HEAD")
    assert u9(repo, capsys, before, head) == []
    assert len(notes(repo, capsys, before)) == 1


def test_the_run_after_a_tightening_that_followed_the_repair_still_fails(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: HEAD is G1 (a tightening after the repair) and `--base` the old break; the head rule must not make this
    look like a repair. Main before G1 parses, so there is nothing to repair, and the message says so."""
    base_files(repo, GOOD.replace(STRICT, LOOSE))
    b1 = put(repo, BROKEN.replace(STRICT, LOOSE))
    put(repo, GOOD.replace(STRICT, LOOSE))
    g1 = put(repo, GOOD)
    assert u9(repo, capsys, b1, g1) == ["Cargo.toml"]
    assert "parses again" in u9_message(repo, capsys, b1, g1)


def test_a_new_break_after_a_repair_is_another_breaking_commit_and_the_message_says_so(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Defect: a PR cut from the first break (B1) is judged against the second one (B2); the searches find different
    breaking commits and the PR is no repair."""
    base_files(repo, GOOD.replace(STRICT, LOOSE))
    b1 = put(repo, BROKEN.replace(STRICT, LOOSE))
    put(repo, GOOD.replace(STRICT, LOOSE))
    put(repo, GOOD)
    b2 = put(repo, BROKEN)
    git(repo, "checkout", "-q", "-b", "fix", b1)
    write_file(repo, "Cargo.toml", GOOD.replace(STRICT, LOOSE))
    assert u9(repo, capsys, b2) == ["Cargo.toml"]
    assert "different commits" in u9_message(repo, capsys, b2)
