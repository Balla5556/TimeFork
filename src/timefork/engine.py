from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


REPO_DIR_NAME = ".timefork"
EVENTS_FILE_NAME = "events.jsonl"
BRANCHES_FILE_NAME = "branches.json"


class TimeForkError(Exception):
    """Base exception for repository errors."""


class RepoNotInitializedError(TimeForkError):
    """Raised when the repository metadata is missing."""


@dataclass(slots=True)
class Event:
    event_id: str
    parent_id: str | None
    branch: str
    action: str
    payload: dict[str, Any]
    created_at: str


class TimeForkRepo:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.repo_dir = self.root / REPO_DIR_NAME
        self.events_path = self.repo_dir / EVENTS_FILE_NAME
        self.branches_path = self.repo_dir / BRANCHES_FILE_NAME

    def init(self) -> None:
        self.repo_dir.mkdir(parents=True, exist_ok=True)
        if not self.events_path.exists():
            self.events_path.write_text("", encoding="utf-8")
        if not self.branches_path.exists():
            self._write_branches({"main": None})

    def append_event(
        self,
        branch: str,
        action: str,
        payload: dict[str, Any],
    ) -> Event:
        self._require_repo()
        branches = self._read_branches()
        if branch not in branches:
            raise TimeForkError(f"Unknown branch '{branch}'. Create it with 'fork' first.")

        event = Event(
            event_id=self._next_event_id(),
            parent_id=branches[branch],
            branch=branch,
            action=action,
            payload=payload,
            created_at=datetime.now(UTC).isoformat(),
        )
        with self.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(event), sort_keys=True) + "\n")
        branches[branch] = event.event_id
        self._write_branches(branches)
        return event

    def fork_branch(self, new_branch: str, from_ref: str) -> str | None:
        self._require_repo()
        branches = self._read_branches()
        if new_branch in branches:
            raise TimeForkError(f"Branch '{new_branch}' already exists.")
        base_id = self.resolve_ref(from_ref)
        branches[new_branch] = base_id
        self._write_branches(branches)
        return base_id

    def list_branches(self) -> dict[str, str | None]:
        self._require_repo()
        return self._read_branches()

    def resolve_ref(self, ref: str) -> str | None:
        self._require_repo()
        if "@" not in ref:
            branches = self._read_branches()
            if ref in branches:
                return branches[ref]
            if ref.startswith("evt-"):
                return ref
            raise TimeForkError(f"Unknown ref '{ref}'.")

        branch, revision_text = ref.split("@", 1)
        revision = int(revision_text)
        lineage = self.lineage(branch)
        if revision < 0 or revision >= len(lineage):
            raise TimeForkError(
                f"Revision {revision} is out of range for branch '{branch}'."
            )
        return lineage[revision].event_id

    def lineage(self, ref: str) -> list[Event]:
        self._require_repo()
        head = self.resolve_ref(ref) if "@" not in ref or not ref.startswith("evt-") else ref
        if head is None:
            return []
        events = self._read_events()
        chain: list[Event] = []
        current = head
        while current is not None:
            event = events.get(current)
            if event is None:
                raise TimeForkError(f"Missing event '{current}' referenced by history.")
            chain.append(event)
            current = event.parent_id
        chain.reverse()
        return chain

    def state_at(self, ref: str) -> dict[str, Any]:
        state: dict[str, Any] = {}
        for event in self.lineage(ref):
            self._apply_event(state, event)
        return state

    def diff(self, from_ref: str, to_ref: str) -> dict[str, Any]:
        before = self.state_at(from_ref)
        after = self.state_at(to_ref)
        diff: dict[str, Any] = {
            "added": {},
            "removed": {},
            "changed": {},
        }
        before_keys = set(before)
        after_keys = set(after)

        for key in sorted(after_keys - before_keys):
            diff["added"][key] = after[key]
        for key in sorted(before_keys - after_keys):
            diff["removed"][key] = before[key]
        for key in sorted(before_keys & after_keys):
            if before[key] != after[key]:
                diff["changed"][key] = {
                    "from": before[key],
                    "to": after[key],
                }
        return diff

    def _apply_event(self, state: dict[str, Any], event: Event) -> None:
        action = event.action
        payload = event.payload

        if action == "set":
            state[payload["key"]] = payload["value"]
            return
        if action == "delete":
            state.pop(payload["key"], None)
            return
        if action == "increment":
            key = payload["key"]
            amount = payload.get("amount", 1)
            current = state.get(key, 0)
            if not isinstance(current, (int, float)):
                raise TimeForkError(f"Cannot increment non-numeric key '{key}'.")
            state[key] = current + amount
            return
        if action == "append":
            key = payload["key"]
            current = state.setdefault(key, [])
            if not isinstance(current, list):
                raise TimeForkError(f"Cannot append to non-list key '{key}'.")
            current.append(payload["value"])
            return
        if action == "merge":
            values = payload.get("values", {})
            if not isinstance(values, dict):
                raise TimeForkError("'merge' payload must contain an object under 'values'.")
            state.update(values)
            return

        raise TimeForkError(f"Unsupported action '{action}'.")

    def _read_events(self) -> dict[str, Event]:
        events: dict[str, Event] = {}
        if not self.events_path.exists():
            return events
        with self.events_path.open("r", encoding="utf-8") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line:
                    continue
                data = json.loads(line)
                event = Event(**data)
                events[event.event_id] = event
        return events

    def _read_branches(self) -> dict[str, str | None]:
        return json.loads(self.branches_path.read_text(encoding="utf-8"))

    def _write_branches(self, branches: dict[str, str | None]) -> None:
        self.branches_path.write_text(
            json.dumps(branches, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def _next_event_id(self) -> str:
        events = self._read_events()
        return f"evt-{len(events) + 1:06d}"

    def _require_repo(self) -> None:
        if not self.repo_dir.exists() or not self.branches_path.exists():
            raise RepoNotInitializedError(
                "TimeFork repository not initialized. Run 'timefork init' first."
            )
