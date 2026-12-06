"""Case details and transition responses must represent one committed version."""

import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from app import db, workflow


class SnapshotConsistencyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)
        with closing(db.connect(self.path)) as conn:
            conn.execute("PRAGMA journal_mode=WAL")

    def test_detail_case_and_events_share_a_snapshot_during_concurrent_write(self):
        with closing(db.connect(self.path)) as conn:
            changed = False

            def trace(statement):
                nonlocal changed
                if not changed and statement.startswith(
                    "SELECT created_at,actor,action,detail FROM events"
                ):
                    changed = True
                    with closing(db.connect(self.path)) as other, other:
                        other.execute("UPDATE cases SET version=version+1 WHERE id=1")
                        other.execute(
                            "INSERT INTO events(case_id,actor,action,detail) VALUES (1,'परीक्षक','test','बदलाव')"
                        )

            conn.set_trace_callback(trace)
            result = db.detail(conn, 1)
            conn.set_trace_callback(None)
            self.assertTrue(changed)
            self.assertEqual(result["case"]["version"], 0)
            self.assertEqual(len(result["events"]), 1)
            current = db.detail(conn, 1)
            self.assertEqual(current["case"]["version"], 1)
            self.assertEqual(len(current["events"]), 2)

    def test_transition_response_is_not_changed_by_a_subsequent_writer(self):
        original_detail = db.detail
        attempt = threading.Event()
        completed = threading.Event()
        failures = []

        def writer():
            try:
                with closing(db.connect(self.path)) as other:
                    attempt.set()
                    workflow.transition(
                        other, 1, {"version": 1, "action": "advance"}, "दूसरा"
                    )
            except Exception as exc:
                failures.append(exc)
            finally:
                completed.set()

        worker = threading.Thread(target=writer)

        def detail_at_race(conn, case_id):
            if not worker.is_alive() and not completed.is_set():
                worker.start()
                self.assertTrue(attempt.wait(timeout=5))
                if not conn.in_transaction:
                    self.assertTrue(completed.wait(timeout=5))
            return original_detail(conn, case_id)

        with (
            closing(db.connect(self.path)) as conn,
            patch("app.workflow.detail", side_effect=detail_at_race),
        ):
            result = workflow.transition(
                conn, 1, {"version": 0, "action": "advance"}, "पहला"
            )
        worker.join(timeout=10)
        self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(result["case"]["status"], "inquiry")
        self.assertEqual(result["case"]["version"], 1)
        self.assertEqual(len(result["events"]), 2)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(db.detail(conn, 1)["case"]["status"], "review")
