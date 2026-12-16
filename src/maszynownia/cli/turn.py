"""`masz tura start|zamknij|porzuc`: the turn contract of an agent run (ADR 0008)."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys

from maszynownia.common import GitError
from maszynownia.turn import ROLES, Outcome, Turn, TurnError, abandon, close, protected, start


def add_turn_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser], root: argparse.ArgumentParser) -> None:
    """`masz tura ...`; `root` is a parent parser carrying --root."""
    tura = sub.add_parser("tura", help="agent turn: order before the agent runs, check and commit after it")
    steps = tura.add_subparsers(dest="step", required=True)

    begin = steps.add_parser("start", parents=[root], help="record the turn order in .masz/tmp/tura.json")
    begin.add_argument("--rola", choices=tuple(ROLES), required=True, help="agent that works in the turn")
    begin.add_argument("--zmiana", default="", help="change ID (openspec/changes/<id>)")
    begin.add_argument("--zakres", action="append", default=[], help="glob the agent may change (repeatable)")
    begin.add_argument("--narzedzia", default="", help="allowed tools, comma separated (recorded)")
    begin.add_argument("--kroki", type=int, help="step budget (recorded, not enforced by masz)")
    begin.add_argument("--koszt", default="", help="cost budget, e.g. '2 USD' (recorded, not enforced by masz)")
    begin.add_argument("--wynik", default="", help="expected result in one sentence")
    begin.add_argument("--json", action="store_true", help="machine-readable output")
    begin.set_defaults(run=turn_start)

    end = steps.add_parser("zamknij", parents=[root], help="check the changed files against the scope and commit")
    end.add_argument("-m", "--message", default="", help="commit message (conventional commits)")
    end.add_argument("--koszt", default="", help="cost of the turn, when known (reported)")
    end.add_argument("--json", action="store_true", help="machine-readable output")
    end.set_defaults(run=turn_close)

    drop = steps.add_parser("porzuc", parents=[root], help="drop the open turn without committing")
    drop.set_defaults(run=turn_abandon)


def _brief(turn: Turn) -> str:
    budget = f"{turn.max_steps or '-'} steps, cost {turn.max_cost or '-'} (recorded, not enforced by masz)"
    scope = ", ".join(turn.scope) if turn.scope else "none: read-only, any change rejects the turn"
    return "\n".join(
        [
            f"masz tura: open - {turn.role}, change {turn.change or '-'}, {turn.branch}@{turn.head[:12]}",
            f"scope: {scope}",
            f"always outside the scope: {', '.join(protected(turn.role))}",
            f"tools: {', '.join(turn.tools) or '-'}",
            f"budget: {budget}",
            f"expected result: {turn.expected or '-'}",
            "do not commit: masz checks the scope and commits at `masz tura zamknij`",
        ]
    )


def turn_start(args: argparse.Namespace) -> int:
    tools = tuple(name.strip() for name in args.narzedzia.split(",") if name.strip())
    order = Turn(args.rola, args.zmiana, "", "", tuple(args.zakres), tools, args.kroki, args.koszt, args.wynik, "")
    try:
        turn = start(args.root, order)
    except (TurnError, GitError) as exc:
        print(f"masz tura start: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(dataclasses.asdict(turn), indent=2, ensure_ascii=False) if args.json else _brief(turn))
    return 0


def _report(outcome: Outcome) -> None:
    if outcome.status == "committed" and outcome.commit:
        print(f"masz tura: committed {outcome.commit[:12]} ({len(outcome.files)} files): {', '.join(outcome.files)}")
    elif outcome.status == "empty":
        print("masz tura: closed, nothing changed, nothing committed")
    else:
        print("masz tura: REJECTED, nothing committed; the turn stays open", file=sys.stderr)
        for problem in outcome.problems:
            print(f"  {problem}", file=sys.stderr)
        print(
            "Revert the files outside the scope and run `masz tura zamknij` again, or drop the turn: masz tura porzuc",
            file=sys.stderr,
        )


def turn_close(args: argparse.Namespace) -> int:
    try:
        outcome = close(args.root, args.message, args.koszt)
    except (TurnError, GitError) as exc:
        print(f"masz tura zamknij: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(dataclasses.asdict(outcome), indent=2, ensure_ascii=False))
    else:
        _report(outcome)
    return 1 if outcome.status == "rejected" else 0


def turn_abandon(args: argparse.Namespace) -> int:
    try:
        turn, files = abandon(args.root)
    except (TurnError, GitError) as exc:
        print(f"masz tura porzuc: {exc}", file=sys.stderr)
        return 1
    left = ", ".join(files) if files else "none"
    print(f"masz tura: dropped the turn of {turn.role}, nothing committed; changed files left in the tree: {left}")
    return 0
