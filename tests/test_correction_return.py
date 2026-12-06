"""The correction loop is an officer-recorded demo, not applicant messaging."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import db, workflow


class CorrectionReturnTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "cases.sqlite")
        db.initialize(self.path)

    def test_return_and_resubmission_keep_reason_history_and_versions(self):
        with closing(db.connect(self.path)) as conn:
            returned = workflow.transition(
                conn,
                3,
                {
                    "version": 0,
                    "action": "return_for_correction",
                    "reason": "विलेख का स्पष्ट अंश आवश्यक है।",
                },
                "परीक्षक",
            )
            self.assertEqual(returned["case"]["status"], "returned_correction")
            self.assertEqual(
                returned["case"]["priority"],
                "सुधार का जवाब प्रतीक्षित; चकबंदी की स्थिति की पुष्टि आवश्यक",
            )
            self.assertEqual(returned["case"]["version"], 1)
            self.assertIn("विलेख का स्पष्ट अंश आवश्यक है।", returned["events"][-1]["detail"])
            self.assertEqual(returned["events"][-1]["action"], "return_for_correction")

            for payload in (
                {"version": 1, "action": "record_resubmission", "reason": "  "},
                {"version": 0, "action": "record_resubmission", "reason": "अंश मिला।"},
                {"version": 1, "action": "approve", "reason": "अनुमोदन"},
                {
                    "version": 1,
                    "action": "record_resubmission",
                    "reason": "मिला",
                    "notice_status": "unknown",
                },
            ):
                with (
                    self.subTest(payload=payload),
                    self.assertRaises(workflow.WorkflowError),
                ):
                    workflow.transition(conn, 3, payload, "परीक्षक")
            self.assertEqual(db.detail(conn, 3), returned)

            resumed = workflow.transition(
                conn,
                3,
                {
                    "version": 1,
                    "action": "record_resubmission",
                    "reason": "संशोधित अंश प्राप्त होने की जानकारी दर्ज।",
                },
                "परीक्षक",
            )
            self.assertEqual(resumed["case"]["status"], "inquiry")
            self.assertEqual(resumed["case"]["version"], 2)
            self.assertEqual(resumed["events"][-1]["action"], "record_resubmission")
            self.assertIn(
                "संशोधित अंश प्राप्त होने की जानकारी दर्ज।", resumed["events"][-1]["detail"]
            )

        with closing(db.connect(self.path)) as conn:
            self.assertEqual(db.detail(conn, 3), resumed)

    def test_actions_are_stage_limited_and_return_requires_a_reason(self):
        with closing(db.connect(self.path)) as conn:
            for case_id, action, reason in (
                (1, "return_for_correction", "विवरण"),
                (2, "return_for_correction", "विवरण"),
                (3, "return_for_correction", ""),
                (3, "record_resubmission", "विवरण"),
            ):
                with (
                    self.subTest(case_id=case_id, action=action),
                    self.assertRaises(workflow.WorkflowError),
                ):
                    workflow.transition(
                        conn,
                        case_id,
                        {"version": 0, "action": action, "reason": reason},
                        "परीक्षक",
                    )
                self.assertEqual(db.detail(conn, case_id)["case"]["version"], 0)


if __name__ == "__main__":
    unittest.main()
