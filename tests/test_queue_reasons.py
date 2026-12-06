"""Queue labels describe recorded issues without changing their rank."""

import unittest

from app.db import case_dict


class QueueReasonsTest(unittest.TestCase):
    def case(self, status="inquiry", objection="unknown", consolidation="unknown"):
        return case_dict(
            {
                "status": status,
                "objection": objection,
                "consolidation": consolidation,
                "notice_status": "unknown",
                "documents": "[]",
            }
        )

    def test_only_recorded_issues_appear_in_queue_reason(self):
        for objection, consolidation, label in (
            ("present", "clear", "आपत्ति दर्ज है"),
            ("none", "unclear", "चकबंदी की स्थिति की पुष्टि आवश्यक"),
            ("present", "unclear", "आपत्ति दर्ज है; चकबंदी की स्थिति की पुष्टि आवश्यक"),
        ):
            with self.subTest(objection=objection, consolidation=consolidation):
                case = self.case(objection=objection, consolidation=consolidation)
                self.assertEqual((case["priority"], case["priority_rank"]), (label, 0))

    def test_correction_wait_includes_recorded_issue_without_changing_rank(self):
        case = self.case(
            status="returned_correction", objection="present", consolidation="unclear"
        )
        self.assertEqual(
            case["priority"],
            "सुधार का जवाब प्रतीक्षित; आपत्ति दर्ज है; चकबंदी की स्थिति की पुष्टि आवश्यक",
        )
        self.assertEqual(case["priority_rank"], 2)
        self.assertEqual(
            self.case(status="returned_correction")["priority"], "सुधार का जवाब प्रतीक्षित"
        )

    def test_decided_case_is_still_marked_as_decided(self):
        case = self.case(
            status="rejected", objection="present", consolidation="unclear"
        )
        self.assertEqual((case["priority"], case["priority_rank"]), ("निर्णय दर्ज", 3))


if __name__ == "__main__":
    unittest.main()
