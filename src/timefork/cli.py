from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .engine import RepoNotInitializedError, TimeForkError, TimeForkRepo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="timefork",
        description="Event-sourced time-travel state engine with branching timelines.",
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Path to the project root that stores the .timefork metadata directory.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize a TimeFork repository.")
    init_parser.set_defaults(handler=handle_init)

    branches_parser = subparsers.add_parser("branches", help="List known branches.")
    branches_parser.set_defaults(handler=handle_branches)

    append_parser = subparsers.add_parser("append", help="Append an event to a branch.")
    append_parser.add_argument("branch")
    append_parser.add_argument(
        "action",
        choices=["set", "delete", "increment", "append", "merge"],
    )
    append_parser.add_argument("--key")
    append_parser.add_argument("--value")
    append_parser.add_argument("--amount", type=float)
    append_parser.add_argument(
        "--data",
        help="Raw JSON payload for advanced cases. Overrides the shortcut flags.",
    )
    append_parser.set_defaults(handler=handle_append)

    fork_parser = subparsers.add_parser("fork", help="Create a new branch from a ref.")
    fork_parser.add_argument("new_branch")
    fork_parser.add_argument("--from", dest="from_ref", default="main")
    fork_parser.set_defaults(handler=handle_fork)

    show_parser = subparsers.add_parser("show", help="Materialize state at a ref.")
    show_parser.add_argument("ref")
    show_parser.set_defaults(handler=handle_show)

    timeline_parser = subparsers.add_parser("timeline", help="Show the event lineage for a ref.")
    timeline_parser.add_argument("ref")
    timeline_parser.set_defaults(handler=handle_timeline)

    diff_parser = subparsers.add_parser("diff", help="Diff two refs.")
    diff_parser.add_argument("from_ref")
    diff_parser.add_argument("to_ref")
    diff_parser.set_defaults(handler=handle_diff)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo = TimeForkRepo(Path(args.repo))
    try:
        return args.handler(args, repo)
    except (TimeForkError, RepoNotInitializedError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def handle_init(_: argparse.Namespace, repo: TimeForkRepo) -> int:
    repo.init()
    print(f"Initialized TimeFork repository in {repo.repo_dir}")
    return 0


def handle_branches(_: argparse.Namespace, repo: TimeForkRepo) -> int:
    print(json.dumps(repo.list_branches(), indent=2, sort_keys=True))
    return 0


def handle_append(args: argparse.Namespace, repo: TimeForkRepo) -> int:
    payload = parse_payload(args)
    event = repo.append_event(args.branch, args.action, payload)
    print(json.dumps(asdict(event), indent=2, sort_keys=True))
    return 0


def handle_fork(args: argparse.Namespace, repo: TimeForkRepo) -> int:
    base_id = repo.fork_branch(args.new_branch, args.from_ref)
    print(
        json.dumps(
            {
                "branch": args.new_branch,
                "from": args.from_ref,
                "base_event_id": base_id,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def handle_show(args: argparse.Namespace, repo: TimeForkRepo) -> int:
    state = repo.state_at(args.ref)
    print(json.dumps(state, indent=2, sort_keys=True))
    return 0


def handle_timeline(args: argparse.Namespace, repo: TimeForkRepo) -> int:
    timeline = [
        asdict(event)
        for event in repo.lineage(args.ref)
    ]
    print(json.dumps(timeline, indent=2, sort_keys=True))
    return 0


def handle_diff(args: argparse.Namespace, repo: TimeForkRepo) -> int:
    diff = repo.diff(args.from_ref, args.to_ref)
    print(json.dumps(diff, indent=2, sort_keys=True))
    return 0


def parse_payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.data:
        payload = json.loads(args.data)
        if not isinstance(payload, dict):
            raise TimeForkError("Payload passed to --data must be a JSON object.")
        return payload

    if args.action == "set":
        _require_fields(args, "key", "value")
        return {"key": args.key, "value": parse_json_value(args.value)}
    if args.action == "delete":
        _require_fields(args, "key")
        return {"key": args.key}
    if args.action == "increment":
        _require_fields(args, "key")
        amount = args.amount if args.amount is not None else 1
        return {"key": args.key, "amount": amount}
    if args.action == "append":
        _require_fields(args, "key", "value")
        return {"key": args.key, "value": parse_json_value(args.value)}
    if args.action == "merge":
        if args.value is None:
            raise TimeForkError("Action 'merge' expects --value with a JSON object.")
        values = parse_json_value(args.value)
        if not isinstance(values, dict):
            raise TimeForkError("Action 'merge' expects --value to decode to a JSON object.")
        return {"values": values}
    raise TimeForkError(f"Unsupported action '{args.action}'.")


def parse_json_value(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _require_fields(args: argparse.Namespace, *fields: str) -> None:
    missing = [field for field in fields if getattr(args, field) is None]
    if missing:
        formatted = ", ".join(f"--{field}" for field in missing)
        raise TimeForkError(f"Missing required arguments for this action: {formatted}")


if __name__ == "__main__":
    raise SystemExit(main())
