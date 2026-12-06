"""Regression checks for initialization and stage-specific inquiry data."""

import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class DomainRegressionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)

    def test_existing_empty_database_is_not_reseeded(self):
        with closing(db.connect(self.path)) as conn, conn:
            conn.execute("DELETE FROM events")
            conn.execute("DELETE FROM cases")
        db.initialize(self.path)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(
                conn.execute("SELECT count(*) FROM cases").fetchone()[0], 0
            )
            self.assertEqual(
                conn.execute("SELECT count(*) FROM events").fetchone()[0], 0
            )

    def test_concurrent_first_initialization_creates_one_seed_set(self):
        path = str(Path(self.temp.name) / "concurrent.sqlite3")
        barrier = threading.Barrier(2)
        failures = []

        def initialize():
            try:
                barrier.wait(timeout=5)
                db.initialize(path)
            except Exception as exc:
                failures.append(exc)

        threads = [threading.Thread(target=initialize) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(failures, [])
        with closing(db.connect(path)) as conn:
            self.assertEqual(
                conn.execute("SELECT count(*) FROM cases").fetchone()[0], len(db.SEEDS)
            )
            self.assertEqual(
                conn.execute("SELECT count(*) FROM events").fetchone()[0], len(db.SEEDS)
            )

    def test_inquiry_fields_cannot_change_outside_inquiry(self):
        with closing(db.connect(self.path)) as conn:
            initial = db.detail(conn, 1)
            with self.assertRaises(workflow.WorkflowError):
                workflow.transition(
                    conn,
                    1,
                    {"version": 0, "action": "advance", "notice_status": "verified"},
                    "परीक्षक",
                )
            self.assertEqual(db.detail(conn, 1), initial)

            inquiry = workflow.transition(
                conn,
                1,
                {
                    "version": 0,
                    "action": "advance",
                    "notice_status": "unknown",
                    "objection": "unknown",
                    "consolidation": "unknown",
                    "field_notes": "",
                },
                "परीक्षक",
            )
            review = workflow.transition(
                conn,
                1,
                {
                    "version": inquiry["case"]["version"],
                    "action": "advance",
                    "notice_status": "verified",
                    "objection": "none",
                    "consolidation": "clear",
                    "field_notes": "कृत्रिम जाँच",
                },
                "परीक्षक",
            )
            with self.assertRaises(workflow.WorkflowError):
                workflow.transition(
                    conn,
                    1,
                    {
                        "version": review["case"]["version"],
                        "action": "approve",
                        "reason": "परीक्षण",
                        "field_notes": "बदली टिप्पणी",
                    },
                    "परीक्षक",
                )
            self.assertEqual(db.detail(conn, 1), review)
            decided = workflow.transition(
                conn,
                1,
                {
                    "version": review["case"]["version"],
                    "action": "approve",
                    "reason": "परीक्षण",
                    "notice_status": "verified",
                    "objection": "none",
                    "consolidation": "clear",
                    "field_notes": "कृत्रिम जाँच",
                },
                "परीक्षक",
            )
            self.assertEqual(decided["case"]["status"], "approved")
