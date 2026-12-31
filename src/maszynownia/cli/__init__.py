"""Command line entry point `masz` (composition root: wires common and the rule modules)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from maszynownia.cli import commands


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


def _add_zamknij(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    zamknij = sub.add_parser(
        "zamknij", help="apply a built change to the main spec and archive it (ADR 0019); commits nothing"
    )
    zamknij.add_argument("change", help="change ID (directory under openspec/changes/)")
    zamknij.add_argument(
        "--recenzja",
        required=True,
        help='review of the diff: "<who>: znaleziono: <what>; poprawiono: <what>", '
        'or "<who>: znaleziono: nic; sprawdzono: <what>"',
    )
    zamknij.add_argument("--podglad", default="", help="when the owner saw the change and the answer (ADR 0020)")
    zamknij.add_argument(
        "--cel", action="append", default=[], help='"<capability>: <sentence>" for a new capability (repeatable)'
    )
    _root(zamknij)
    zamknij.set_defaults(run=commands.zamknij)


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

    baseline = sub.add_parser("baseline", help="record current U2/U3/L7 violations in .masz/baseline.json")
    baseline.add_argument("--write", action="store_true", required=True, help="write the file")
    _root(baseline)
    baseline.set_defaults(run=commands.baseline)

    akceptuj = sub.add_parser(
        "akceptuj", help="record who accepted a change's spec or plan (another model than the author's, or the owner)"
    )
    akceptuj.add_argument("change", help="change ID (directory under openspec/changes/)")
    akceptuj.add_argument(
        "--etap", choices=("spec", "plan"), help="what is accepted; a small change (ADR 0019) takes none"
    )
    akceptuj.add_argument("--kto", help="who accepts: the reviewer's <model>, or the owner")
    akceptuj.add_argument("--dowod", help="note on the review: result, date, remarks; for Z3 also the security review")
    akceptuj.add_argument("--wycofaj", action="store_true", help="withdraw the acceptance instead")
    _root(akceptuj)
    akceptuj.set_defaults(run=commands.akceptuj)

    stan = sub.add_parser("stan", help="trace: capability -> requirement -> scenario -> test -> result")
    stan.add_argument("--json", action="store_true", help="machine-readable output")
    _junit(stan)
    _root(stan)
    stan.set_defaults(run=commands.stan)

    _add_zamknij(sub)
    _add_wersje(sub)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run `masz`; the exit code comes from the subcommand."""
    args = _parser().parse_args(argv)
    code: int = args.run(args)
    return code
