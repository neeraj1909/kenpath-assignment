"""Display known history states in Hindi without rewriting officer input."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class HistoryHindiTest(unittest.TestCase):
    def test_initial_and_changed_checks_are_hindi_and_notes_are_verbatim(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "cases.sqlite3")
            db.initialize(path)
            with closing(db.connect(path)) as conn:
                initial = db.detail(conn, 2)["events"][0]
                self.assertEqual(initial["action"], "created")
                self.assertIn("नोटिस: जानकारी उपलब्ध नहीं", initial["detail"])
                self.assertIn("आपत्ति: आपत्ति दर्ज", initial["detail"])
                reason = "जाँच नोट: present → none और review शब्द ज्यों के त्यों रखें।"
                result = workflow.transition(
                    conn,
                    2,
                    {
                        "version": 0,
                        "action": "advance",
                        "objection": "resolved",
                        "reason": reason,
                    },
                    "परीक्षक",
                )
                event = result["events"][-1]
                self.assertEqual(event["action"], "advance")
                self.assertIn("जाँच → समीक्षा", event["detail"])
                self.assertIn(
                    "आपत्ति: आपत्ति दर्ज → आपत्ति के निस्तारण की जानकारी दर्ज", event["detail"]
                )
                self.assertIn("नोटिस: जानकारी उपलब्ध नहीं", event["detail"])
                self.assertIn(reason, event["detail"])
