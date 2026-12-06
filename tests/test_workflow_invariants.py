"""Critical invariants at the SQLite and workflow boundary."""

import tempfile
import threading
import unittest
from pathlib import Path

from app import db, workflow


class WorkflowInvariantTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)

    def test_event_failure_rolls_back_case_change(self):
        with db.connect(self.path) as conn:
            before = db.detail(conn, 1)
            conn.execute(
                "CREATE TRIGGER reject_test_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'test failure'); END"
            )
            with self.assertRaises(Exception):
                workflow.transition(
                    conn, 1, {"version": 0, "action": "advance"}, "परीक्षक"
                )
            self.assertEqual(db.detail(conn, 1), before)

    def test_parallel_updates_have_one_winner_and_one_event(self):
        barrier = threading.Barrier(2)
        results = []

        def change():
            with db.connect(self.path) as conn:
                barrier.wait(timeout=5)
                try:
                    workflow.transition(
                        conn, 1, {"version": 0, "action": "advance"}, "परीक्षक"
                    )
                    results.append("ok")
                except workflow.WorkflowError as exc:
                    results.append(exc.status)

        threads = [threading.Thread(target=change) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertCountEqual(results, ["ok", 409])
        with db.connect(self.path) as conn:
            detail = db.detail(conn, 1)
            self.assertEqual(detail["case"]["version"], 1)
            self.assertEqual(detail["case"]["status"], "inquiry")
            self.assertEqual(len(detail["events"]), 2)


if __name__ == "__main__":
    unittest.main()
