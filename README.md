# TimeFork

TimeFork is a small event-sourced engine for people who want their state to behave more like Git: immutable history, replayable state, explicit branching, and cheap diffs between alternate futures.

It is intentionally unusual for a portfolio project. Instead of building another CRUD app, this repo shows systems thinking:

- immutable event logs
- branchable state timelines
- revision-addressable history
- materialized state reconstruction
- state diffs across alternate futures
- clean CLI ergonomics with zero runtime dependencies

## Why this feels top-tier

Most GitHub projects stop at shipping features. Better ones expose a model of time, history, and decision-making. TimeFork demonstrates event sourcing, auditability, reproducibility, and branching simulation in a compact codebase you can explain in interviews.

This is the kind of project that signals:

- you understand state machines, not just APIs
- you can design append-only storage and replay logic
- you can think in terms of timelines, not only current values
- you can package a concept into a usable CLI with tests

## Core Idea

Every change becomes an immutable event:

```json
{
  "event_id": "evt-000002",
  "parent_id": "evt-000001",
  "branch": "main",
  "action": "increment",
  "payload": {"key": "score", "amount": 2}
}
```

Branches do not copy state. They only point to a different head event. That means you can fork a timeline, explore an alternative sequence of changes, and compare outcomes later.

## Install

```bash
python -m pip install -e .
```

Or run it directly:

```bash
PYTHONPATH=src python -m timefork.cli --help
```

## Quick Start

```bash
timefork --repo demo init
timefork --repo demo append main set --key phase --value '"draft"'
timefork --repo demo append main increment --key score --amount 2
timefork --repo demo fork launch-candidate --from main
timefork --repo demo append launch-candidate set --key phase --value '"ready"'
timefork --repo demo append launch-candidate append --key notes --value '"security-reviewed"'
timefork --repo demo show main
timefork --repo demo show launch-candidate
timefork --repo demo diff main launch-candidate
timefork --repo demo timeline launch-candidate
```

Example diff:

```json
{
  "added": {
    "notes": [
      "security-reviewed"
    ]
  },
  "removed": {},
  "changed": {
    "phase": {
      "from": "draft",
      "to": "ready"
    }
  }
}
```

## Commands

- `timefork init` initializes the repository metadata.
- `timefork branches` lists known branches and their current heads.
- `timefork append <branch> <action>` appends an immutable event.
- `timefork fork <new-branch> --from <ref>` creates a new branch from a branch, event id, or revision ref.
- `timefork show <ref>` reconstructs state at a branch or revision.
- `timefork diff <from-ref> <to-ref>` compares materialized states.
- `timefork timeline <ref>` prints the exact lineage of events.

Refs support:

- branch names like `main`
- explicit event ids like `evt-000003`
- revision refs like `main@1`

## Supported Actions

- `set`: assign a value to a key
- `delete`: remove a key
- `increment`: add to a numeric key
- `append`: push a value into a list key
- `merge`: merge a JSON object into state

## Repo Layout

```text
src/timefork/engine.py   # event store + replay + branching + diffing
src/timefork/cli.py      # command-line interface
tests/test_timefork.py   # end-to-end and engine coverage
```

## What To Do Next

If you want to push this from interesting to elite, the next upgrades are:

1. custom reducer plugins
2. snapshots for large histories
3. Mermaid timeline export
4. conflict detection for divergent branches
5. a small web visualizer

## License

MIT
