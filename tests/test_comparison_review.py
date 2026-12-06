"""A worker can document comparison without making an official finding."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class ComparisonReviewTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)
        with closing(db.connect(self.path)) as conn:
            self.initial = db.create_case(
                conn,
                "परीक्षक",
                {
                    "applicant": "काल्पनिक व्यक्ति",
                    "village": "उदाहरण",
                    "deed_plot": "142",
                    "record_plot": "143",
                },
            )
        self.id = self.initial["case"]["id"]

    def test_record_saves_check_with_sources_history_and_version(self):
        with closing(db.connect(self.path)) as conn:
            saved = workflow.transition(
                conn,
                self.id,
                {
                    "version": 0,
                    "action": "record_comparison",
                    "reason": "अंतर की दोबारा जाँच करें।",
                },
                "परीक्षक",
            )
        with closing(db.connect(self.path)) as conn:
            reopened = db.detail(conn, self.id)
        self.assertEqual(saved, reopened)
        self.assertEqual(saved["case"]["status"], "intake")
        self.assertEqual(saved["case"]["version"], 1)
        self.assertEqual(saved["events"][-1]["actor"], "परीक्षक")
        self.assertEqual(saved["events"][-1]["action"], "record_comparison")
        self.assertIn("अलग विवरण", saved["events"][-1]["detail"])
        self.assertIn("142", saved["events"][-1]["detail"])
        self.assertIn("143", saved["events"][-1]["detail"])
        self.assertIn("अंतर की दोबारा जाँच करें।", saved["events"][-1]["detail"])

    def test_empty_stale_or_extra_changes_leave_no_event(self):
        with closing(db.connect(self.path)) as conn:
            for body, expected in (
                ({"version": 0, "action": "record_comparison", "reason": "  "}, 400),
                ({"version": 1, "action": "record_comparison", "reason": "पुराना"}, 409),
                (
                    {
                        "version": 0,
                        "action": "record_comparison",
                        "reason": "जाँच",
                        "objection": "none",
                    },
                    400,
                ),
            ):
                with (
                    self.subTest(body=body),
                    self.assertRaises(workflow.WorkflowError) as err,
                ):
                    workflow.transition(conn, self.id, body, "परीक्षक")
                self.assertEqual(err.exception.status, expected)
                self.assertEqual(db.detail(conn, self.id), self.initial)

    def test_closed_case_cannot_be_checked(self):
        with closing(db.connect(self.path)) as conn:
            inquiry = workflow.transition(
                conn, self.id, {"version": 0, "action": "advance"}, "परीक्षक"
            )
            review = workflow.transition(
                conn,
                self.id,
                {
                    "version": inquiry["case"]["version"],
                    "action": "advance",
                    "notice_status": "verified",
                    "objection": "none",
                    "consolidation": "clear",
                },
                "परीक्षक",
            )
            closed = workflow.transition(
                conn,
                self.id,
                {
                    "version": review["case"]["version"],
                    "action": "approve",
                    "reason": "डेमो जाँच।",
                },
                "परीक्षक",
            )
            with self.assertRaises(workflow.WorkflowError) as err:
                workflow.transition(
                    conn,
                    self.id,
                    {
                        "version": closed["case"]["version"],
                        "action": "record_comparison",
                        "reason": "टिप्पणी",
                    },
                    "परीक्षक",
                )
            self.assertEqual(err.exception.status, 409)
            self.assertEqual(db.detail(conn, self.id), closed)


if __name__ == "__main__":
    unittest.main()
