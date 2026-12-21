"""View of the checked repository through git: its files, a base revision, ignore rules; `git` for the rest."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path


class GitError(Exception):
    """A git command failed (not a repository, unknown revision, git missing)."""


def git(root: Path, *args: str) -> str:
    """Run `git -C root args...` and return stdout (raises GitError on failure).

    git prints paths and file contents as UTF-8 bytes, so they are decoded as UTF-8 here, never with the locale
    (cp1250 on Windows mangled Polish letters). Bytes that are not UTF-8 survive as surrogates (`surrogateescape`):
    a path stays usable for the file system and content stays detectable as broken (`Repo.read_at(..., raw=True)`).
    """
    executable = shutil.which("git")
    if executable is None:
        raise GitError("git not found on PATH")
    try:
        done = subprocess.run([executable, "-C", str(root), *args], capture_output=True, check=False)
    except OSError as exc:
        raise GitError(str(exc)) from exc
    if done.returncode != 0:
        message = done.stderr.decode("utf-8", errors="replace").strip()  # diagnostics only
        raise GitError(message or f"git {args[0]} exited with {done.returncode}")
    return done.stdout.decode("utf-8", errors="surrogateescape")


@dataclass
class Repo:
    """The repository under check. Paths are repo-relative and use `/`."""

    root: Path
    main_ref: str = "origin/main"  # the default branch (`[repo] default_branch`): the main line of U9

    @cached_property
    def files(self) -> list[str]:
        """Tracked and untracked-but-not-ignored files that exist in the working tree."""
        out = git(self.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        names = sorted({name for name in out.split("\0") if name})
        return [name for name in names if (self.root / name).is_file()]

    def tracked(self, prefix: str) -> list[str]:
        """Files under `prefix` that are in the git index."""
        out = git(self.root, "ls-files", "-z", "--cached", "--", prefix)
        return [name for name in out.split("\0") if name]

    def files_at(self, revision: str, prefix: str) -> set[str]:
        """Files under `prefix` in `revision` (raises GitError for an unknown revision)."""
        git(self.root, "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}")
        out = git(self.root, "ls-tree", "-r", "-z", "--name-only", revision, "--", prefix)
        return {name for name in out.split("\0") if name}

    def changed_since(self, revision: str) -> set[str]:
        """Files changed on this branch since it forked from `revision` (merge base), untracked ones included.

        Diffing against the tip of `revision` would count commits that landed on the target branch
        after the fork as changes of this branch.
        """
        git(self.root, "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}")
        fork = git(self.root, "merge-base", revision, "HEAD").strip()
        diff = git(self.root, "diff", "--name-only", "-z", "--no-renames", fork, "--")
        untracked = git(self.root, "ls-files", "-z", "--others", "--exclude-standard")
        return {name for name in (diff + "\0" + untracked).split("\0") if name}

    def read_at(self, revision: str, path: str, *, raw: bool = False) -> str | None:
        """Content of `path` in `revision`, None when the file is not there (GitError for an unknown revision).

        Decoded like `read` (bytes that are not UTF-8 become U+FFFD), so both sides of a comparison agree; with
        `raw=True` such bytes stay surrogates, for callers that must treat the file as unreadable.
        """
        git(self.root, "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}")
        if path not in self.files_at(revision, path):
            return None
        text = git(self.root, "show", f"{revision}:{path}")
        return text if raw else text.encode("utf-8", errors="surrogateescape").decode("utf-8", errors="replace")

    def is_ignored(self, path: str) -> bool:
        """True when `.gitignore` rules ignore `path` (whether or not it is tracked)."""
        try:
            git(self.root, "check-ignore", "-q", "--no-index", path)
        except GitError:
            return False
        return True

    def read(self, path: str) -> str:
        return (self.root / path).read_text(encoding="utf-8", errors="replace")


def open_repo(root: Path) -> Repo:
    """Open the git work tree containing `root` (raises GitError outside a repository)."""
    top = git(root, "rev-parse", "--show-toplevel").strip()
    return Repo(Path(top))
