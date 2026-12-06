"""Verify distinct officer-recorded objection states in the fictional demo."""

import io
import json
import os
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

from app import ai, db, workflow


class ObjectionResolutionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "cases.sqlite3")
        db.initialize(self.path)

    def test_present_cannot_be_erased_or_hidden_as_unknown(self):
        with closing(db.connect(self.path)) as conn:
            initial = db.detail(conn, 2)
            for value in ("none", "unknown"):
                with (
                    self.subTest(value=value),
                    self.assertRaises(workflow.WorkflowError),
                ):
                    workflow.transition(
                        conn,
                        2,
                        {
                            "version": 0,
                            "action": "save",
                            "objection": value,
                            "reason": "काल्पनिक कारण",
                        },
                        "परीक्षक",
                    )
                self.assertEqual(db.detail(conn, 2), initial)

    def test_resolution_requires_explanation_and_cannot_be_erased(self):
        with closing(db.connect(self.path)) as conn:
            with self.assertRaises(workflow.WorkflowError):
                workflow.transition(
                    conn,
                    2,
                    {"version": 0, "action": "save", "objection": "resolved"},
                    "परीक्षक",
                )
            saved = workflow.transition(
                conn,
                2,
                {
                    "version": 0,
                    "action": "save",
                    "objection": "resolved",
                    "reason": "काल्पनिक सुनवाई विवरण दर्ज।",
                },
                "परीक्षक",
            )
            self.assertEqual(saved["case"]["objection"], "resolved")
            self.assertIn(
                "आपत्ति दर्ज → आपत्ति के निस्तारण की जानकारी दर्ज",
                saved["events"][-1]["detail"],
            )
            for value in ("none", "unknown"):
                with (
                    self.subTest(value=value),
                    self.assertRaises(workflow.WorkflowError),
                ):
                    workflow.transition(
                        conn,
                        2,
                        {
                            "version": 1,
                            "action": "save",
                            "objection": value,
                            "reason": "काल्पनिक कारण",
                        },
                        "परीक्षक",
                    )
                self.assertEqual(db.detail(conn, 2), saved)

    def test_simulated_decision_with_recorded_resolution_and_other_checks(self):
        # This is a demo guard, not a finding of legal compliance.
        for action, expected in (("approve", "approved"), ("reject", "rejected")):
            with (
                self.subTest(action=action),
                tempfile.TemporaryDirectory() as directory,
            ):
                path = os.path.join(directory, "cases.sqlite3")
                db.initialize(path)
                with closing(db.connect(path)) as conn:
                    review = workflow.transition(
                        conn,
                        2,
                        {
                            "version": 0,
                            "action": "advance",
                            "objection": "resolved",
                            "notice_status": "verified",
                            "consolidation": "clear",
                            "reason": "काल्पनिक निस्तारण विवरण दर्ज।",
                        },
                        "परीक्षक",
                    )
                    result = workflow.transition(
                        conn,
                        2,
                        {
                            "version": review["case"]["version"],
                            "action": action,
                            "reason": "डेमो निर्णय।",
                        },
                        "परीक्षक",
                    )
                    self.assertEqual(result["case"]["status"], expected)
                    self.assertEqual(result["case"]["objection"], "resolved")

    def test_ai_receives_recorded_resolution_label(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "जाँचें।"}],
                }
            ],
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ) as opened,
        ):
            ai.assist({"objection": "resolved"}, "review")
            payload = json.loads(opened.call_args.args[0].data)
            self.assertIn(
                "आपत्ति के निस्तारण की जानकारी दर्ज", payload["input"][1]["content"]
            )


if __name__ == "__main__":
    unittest.main()
