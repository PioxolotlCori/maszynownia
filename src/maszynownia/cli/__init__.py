"""Command line entry point `masz` (composition root: wires common and the rule modules)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from maszynownia.cli import commands
from maszynownia.cli.turn import add_turn_parser


def _version() -> str:
    try:
        return version("maszynownia")
    except PackageNotFoundError:
        return "unknown"


def _root(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--root", type=Path, default=Path(), help="directory inside the repository (default: .)")


def _junit(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--junit", type=Path, action="append", default=[], help="JUnit XML report of the test run (repeatable)"
    )


def _base(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--base",
        nargs="?",
        const=commands.DEFAULT_BASE,
        help="git revision to diff against (rules about new files and code need it); "
        "without a value: origin/<[repo] default_branch>",
    )


def _add_wersje(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    wersje = sub.add_parser(
        "wersje",
        help="pinned rule versions (.masz/wersje.toml) against the newest tags: exit 0 clean, 3 dirty, 1 unmeasured",
    )
    wersje.add_argument("--json", action="store_true", help="machine-readable output")
    _root(wersje)
    wersje.set_defaults(run=commands.wersje)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="masz", description="maszynownia: SDLC rules checker")
    parser.add_argument("--version", action="version", version=f"masz {_version()}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check the repository against the maszynownia rules")
    _base(check)
    check.add_argument("--json", action="store_true", help="machine-readable output")
    check.add_argument("--local", action="store_true", help='local run: as [trace] junit = "optional" (never in CI)')
    _junit(check)
    _root(check)
    check.set_defaults(run=commands.check)

    baseline = sub.add_parser("baseline", help="record current U2/U3 violations in .masz/baseline.json")
    baseline.add_argument("--write", action="store_true", required=True, help="write the file")
    _root(baseline)
    baseline.set_defaults(run=commands.baseline)

    akceptuj = sub.add_parser(
        "akceptuj", help="record the acceptance of a change's spec or plan (other-provider verdict or owner)"
    )
    akceptuj.add_argument("change", help="change ID (directory under openspec/changes/)")
    akceptuj.add_argument("--etap", choices=("spec", "plan"), required=True, help="what is accepted")
    akceptuj.add_argument("--kto", help="who accepts: <provider>/<model> of the reviewer, or the owner")
    akceptuj.add_argument(
        "--dowod", help="evidence: werdykt-<etap>.md (at Z3 with a security review) or the owner's message, quote, date"
    )
    akceptuj.add_argument("--wycofaj", action="store_true", help="withdraw the acceptance instead")
    _root(akceptuj)
    akceptuj.set_defaults(run=commands.akceptuj)

    stan = sub.add_parser("stan", help="trace: capability -> requirement -> scenario -> test -> result")
    stan.add_argument("--json", action="store_true", help="machine-readable output")
    _junit(stan)
    _root(stan)
    stan.set_defaults(run=commands.stan)

    _add_wersje(sub)

    with_root = argparse.ArgumentParser(add_help=False)
    _root(with_root)
    add_turn_parser(sub, with_root)

    hook = sub.add_parser("hook", help="agent hook (JSON on stdin)")
    hook.add_argument("event", choices=("pre-tool-use",))
    hook.set_defaults(run=commands.hook)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run `masz`; the exit code comes from the subcommand."""
    args = _parser().parse_args(argv)
    code: int = args.run(args)
    return code
