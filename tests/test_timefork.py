from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from timefork.engine import TimeForkRepo


class TimeForkRepoTests(unittest.TestCase):
    def test_branching_state_and_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = TimeForkRepo(tmpdir)
            repo.init()

            repo.append_event("main", "set", {"key": "mode", "value": "draft"})
            repo.append_event("main", "increment", {"key": "score", "amount": 2})
            repo.fork_branch("experiment", "main")
            repo.append_event("experiment", "set", {"key": "mode", "value": "ship"})
            repo.append_event("experiment", "append", {"key": "notes", "value": "risk-reviewed"})

            self.assertEqual(
                repo.state_at("main"),
                {"mode": "draft", "score": 2},
            )
            self.assertEqual(
                repo.state_at("experiment"),
                {"mode": "ship", "notes": ["risk-reviewed"], "score": 2},
            )
            self.assertEqual(
                repo.diff("main", "experiment"),
                {
                    "added": {"notes": ["risk-reviewed"]},
                    "removed": {},
                    "changed": {"mode": {"from": "draft", "to": "ship"}},
                },
            )

    def test_revision_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = TimeForkRepo(tmpdir)
            repo.init()
            repo.append_event("main", "set", {"key": "phase", "value": "alpha"})
            repo.append_event("main", "set", {"key": "phase", "value": "beta"})
            repo.append_event("main", "set", {"key": "phase", "value": "ga"})

            self.assertEqual(repo.state_at("main@0"), {"phase": "alpha"})
            self.assertEqual(repo.state_at("main@1"), {"phase": "beta"})
            self.assertEqual(repo.state_at("main@2"), {"phase": "ga"})


class TimeForkCliTests(unittest.TestCase):
    def test_cli_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            commands = [
                ["init"],
                ["append", "main", "set", "--key", "name", "--value", '"TimeFork"'],
                ["fork", "demo", "--from", "main"],
                ["append", "demo", "merge", "--value", '{"stars": 1, "status": "wip"}'],
                ["show", "demo"],
            ]

            env = os.environ.copy()
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
            result = None
            for args in commands:
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "timefork.cli",
                        "--repo",
                        tmpdir,
                        *args,
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    env=env,
                )

            self.assertIsNotNone(result)
            state = json.loads(result.stdout)
            self.assertEqual(state, {"name": "TimeFork", "stars": 1, "status": "wip"})


if __name__ == "__main__":
    unittest.main()
