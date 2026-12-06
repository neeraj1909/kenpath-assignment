"""Ensure case history explains checks changed by an officer."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class HistoryIntegrityTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)

    def test_created_event_preserves_initial_checks(self):
        with closing(db.connect(self.path)) as conn:
            created = db.detail(conn, 2)["events"][0]["detail"]
            self.assertIn("आपत्ति: आपत्ति दर्ज", created)
            self.assertIn("नोटिस: जानकारी उपलब्ध नहीं", created)
            self.assertIn("चकबंदी: जानकारी उपलब्ध नहीं", created)

    def test_objection_change_requires_explanation_and_records_previous_value(self):
        with closing(db.connect(self.path)) as conn:
            before = db.detail(conn, 2)
            request = {"version": 0, "action": "advance", "objection": "resolved"}
            with self.assertRaises(workflow.WorkflowError):
                workflow.transition(conn, 2, request, "परीक्षक")
            self.assertEqual(db.detail(conn, 2), before)
            result = workflow.transition(
                conn, 2, {**request, "field_notes": "कृत्रिम अभिलेख जाँचा।"}, "परीक्षक"
            )
            event = result["events"][-1]["detail"]
            self.assertIn("आपत्ति: आपत्ति दर्ज → आपत्ति के निस्तारण की जानकारी दर्ज", event)
            self.assertIn("कृत्रिम अभिलेख जाँचा।", event)

    def test_changed_objection_can_be_explained_with_reason(self):
        with closing(db.connect(self.path)) as conn:
            result = workflow.transition(
                conn,
                2,
                {
                    "version": 0,
                    "action": "advance",
                    "objection": "resolved",
                    "reason": "कृत्रिम रिपोर्ट देखी।",
                },
                "परीक्षक",
            )
            self.assertIn(
                "आपत्ति: आपत्ति दर्ज → आपत्ति के निस्तारण की जानकारी दर्ज",
                result["events"][-1]["detail"],
            )
            self.assertIn("कृत्रिम रिपोर्ट देखी।", result["events"][-1]["detail"])
