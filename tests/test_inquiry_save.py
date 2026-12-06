"""Saving inquiry notes is an explicit, versioned officer action."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class InquirySaveTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)

    def test_save_persists_without_advancing_and_records_history(self):
        with closing(db.connect(self.path)) as conn:
            inquiry = workflow.transition(
                conn, 1, {"version": 0, "action": "advance"}, "परीक्षक"
            )
            saved = workflow.transition(
                conn,
                1,
                {
                    "version": inquiry["case"]["version"],
                    "action": "save",
                    "field_notes": "काल्पनिक जाँच टिप्पणी",
                    "notice_status": "verified",
                },
                "परीक्षक",
            )
        with closing(db.connect(self.path)) as conn:
            reopened = db.detail(conn, 1)
        self.assertEqual(reopened, saved)
        self.assertEqual(saved["case"]["status"], "inquiry")
        self.assertEqual(saved["case"]["version"], inquiry["case"]["version"] + 1)
        self.assertEqual(saved["case"]["field_notes"], "काल्पनिक जाँच टिप्पणी")
        self.assertEqual(saved["case"]["notice_status"], "verified")
        self.assertEqual(len(saved["events"]), len(inquiry["events"]) + 1)
        self.assertEqual(saved["events"][-1]["action"], "save")
        self.assertIn("काल्पनिक जाँच टिप्पणी", saved["events"][-1]["detail"])

    def test_stale_save_and_save_outside_inquiry_leave_history_untouched(self):
        with closing(db.connect(self.path)) as conn:
            initial = db.detail(conn, 1)
            with self.assertRaises(workflow.WorkflowError) as error:
                workflow.transition(conn, 1, {"version": 0, "action": "save"}, "परीक्षक")
            self.assertEqual(error.exception.status, 409)
            self.assertEqual(db.detail(conn, 1), initial)
            inquiry = workflow.transition(
                conn, 1, {"version": 0, "action": "advance"}, "परीक्षक"
            )
            with self.assertRaises(workflow.WorkflowError) as error:
                workflow.transition(
                    conn,
                    1,
                    {"version": 0, "action": "save", "field_notes": "पुराना"},
                    "परीक्षक",
                )
            self.assertEqual(error.exception.status, 409)
            self.assertEqual(db.detail(conn, 1), inquiry)
            review = workflow.transition(
                conn,
                1,
                {"version": inquiry["case"]["version"], "action": "advance"},
                "परीक्षक",
            )
            with self.assertRaises(workflow.WorkflowError) as error:
                workflow.transition(
                    conn,
                    1,
                    {"version": review["case"]["version"], "action": "save"},
                    "परीक्षक",
                )
            self.assertEqual(error.exception.status, 409)
            self.assertEqual(db.detail(conn, 1), review)

    def test_save_keeps_objection_change_explanation_guard(self):
        with closing(db.connect(self.path)) as conn:
            initial = db.detail(conn, 2)
            with self.assertRaises(workflow.WorkflowError):
                workflow.transition(
                    conn,
                    2,
                    {"version": 0, "action": "save", "objection": "resolved"},
                    "परीक्षक",
                )
            self.assertEqual(db.detail(conn, 2), initial)
            saved = workflow.transition(
                conn,
                2,
                {
                    "version": 0,
                    "action": "save",
                    "objection": "resolved",
                    "field_notes": "काल्पनिक आपत्ति स्थिति की जाँच दर्ज",
                },
                "परीक्षक",
            )
            self.assertEqual(saved["case"]["status"], "inquiry")
            self.assertIn(
                "आपत्ति दर्ज → आपत्ति के निस्तारण की जानकारी दर्ज",
                saved["events"][-1]["detail"],
            )


if __name__ == "__main__":
    unittest.main()
