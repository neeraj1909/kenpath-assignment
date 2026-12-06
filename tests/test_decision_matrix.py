"""Exercise the demo's decision gates, not legal rules."""

import itertools
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class DecisionMatrixTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite3")
        db.initialize(self.path)

    def test_decisions_require_each_demo_check(self):
        cases = itertools.product(
            ("approve", "reject"),
            ("unknown", "verified"),
            ("unknown", "none", "present"),
            ("unknown", "clear", "unclear"),
        )
        with closing(db.connect(self.path)) as conn:
            for action, notice, objection, consolidation in cases:
                with self.subTest(
                    action=action,
                    notice=notice,
                    objection=objection,
                    consolidation=consolidation,
                ):
                    # Setup simulates a saved review-stage record; the decision
                    # itself must not alter any check or bypass a guard.
                    conn.execute(
                        "UPDATE cases SET status='review', notice_status=?, objection=?, "
                        "consolidation=? WHERE id=1",
                        (notice, objection, consolidation),
                    )
                    conn.commit()
                    before = db.detail(conn, 1)
                    payload = {
                        "action": action,
                        "version": before["case"]["version"],
                        "reason": "काल्पनिक निर्णय का कारण",
                    }
                    allowed = (notice, objection, consolidation) == (
                        "verified",
                        "none",
                        "clear",
                    )
                    if not allowed:
                        with self.assertRaises(workflow.WorkflowError) as error:
                            workflow.transition(conn, 1, payload, "परीक्षक")
                        self.assertEqual(error.exception.status, 409)
                        self.assertEqual(db.detail(conn, 1), before)
                    else:
                        after = workflow.transition(conn, 1, payload, "परीक्षक")
                        self.assertEqual(
                            after["case"]["status"],
                            "approved" if action == "approve" else "rejected",
                        )
                        self.assertEqual(
                            after["case"]["version"], before["case"]["version"] + 1
                        )
                        self.assertEqual(
                            len(after["events"]), len(before["events"]) + 1
                        )
                        self.assertIn(payload["reason"], after["events"][-1]["detail"])

    def test_decision_reasons_and_stage_are_enforced_without_writes(self):
        with closing(db.connect(self.path)) as conn:
            for status, action, reason in itertools.product(
                ("intake", "inquiry", "review"),
                ("approve", "reject", "return"),
                ("", "   "),
            ):
                with self.subTest(status=status, action=action, reason=repr(reason)):
                    conn.execute("UPDATE cases SET status=? WHERE id=1", (status,))
                    conn.commit()
                    before = db.detail(conn, 1)
                    with self.assertRaises(workflow.WorkflowError):
                        workflow.transition(
                            conn,
                            1,
                            {
                                "action": action,
                                "reason": reason,
                                "version": before["case"]["version"],
                            },
                            "परीक्षक",
                        )
                    self.assertEqual(db.detail(conn, 1), before)
            for status, action in itertools.product(
                ("intake", "inquiry"), ("approve", "reject", "return")
            ):
                with self.subTest(status=status, action=action):
                    conn.execute("UPDATE cases SET status=? WHERE id=1", (status,))
                    conn.commit()
                    before = db.detail(conn, 1)
                    with self.assertRaises(workflow.WorkflowError) as error:
                        workflow.transition(
                            conn,
                            1,
                            {
                                "action": action,
                                "reason": "कारण",
                                "version": before["case"]["version"],
                            },
                            "परीक्षक",
                        )
                    self.assertEqual(error.exception.status, 409)
                    self.assertEqual(db.detail(conn, 1), before)

    def test_save_is_inquiry_only_and_does_not_decide(self):
        with closing(db.connect(self.path)) as conn:
            inquiry = workflow.transition(
                conn, 1, {"action": "advance", "version": 0}, "परीक्षक"
            )
            saved = workflow.transition(
                conn,
                1,
                {
                    "action": "save",
                    "version": inquiry["case"]["version"],
                    "field_notes": "काल्पनिक टिप्पणी",
                },
                "परीक्षक",
            )
            self.assertEqual(saved["case"]["status"], "inquiry")
            self.assertEqual(saved["case"]["field_notes"], "काल्पनिक टिप्पणी")
            self.assertEqual(saved["events"][-1]["action"], "save")
            self.assertEqual(len(saved["events"]), len(inquiry["events"]) + 1)


if __name__ == "__main__":
    unittest.main()
