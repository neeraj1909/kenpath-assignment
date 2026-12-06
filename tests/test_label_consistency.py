"""The model and officer history must describe recorded checks consistently."""

import io
import json
import os
import unittest
from unittest.mock import patch

from app import ai, db


class LabelConsistencyTest(unittest.TestCase):
    def test_ai_input_and_history_use_same_labels_for_recorded_checks(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "जाँच करें।"}],
                }
            ],
        }
        checks = {
            "status": (
                "प्रकरण का चरण",
                (
                    "intake",
                    "inquiry",
                    "review",
                    "approved",
                    "rejected",
                    "returned_correction",
                ),
            ),
            "notice_status": ("नोटिस की स्थिति", ("unknown", "verified")),
            "objection": ("आपत्ति की स्थिति", ("unknown", "none", "present", "resolved")),
            "consolidation": ("चकबंदी की स्थिति", ("unknown", "clear", "unclear")),
        }
        with patch.dict(
            os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True
        ):
            for field, (label, values) in checks.items():
                for value in values:
                    with (
                        self.subTest(field=field, value=value),
                        patch(
                            "urllib.request.OpenerDirector.open",
                            return_value=io.BytesIO(json.dumps(response).encode()),
                        ) as opened,
                    ):
                        self.assertTrue(
                            ai.assist({field: value}, "inquiry")["available"]
                        )
                        payload = json.loads(opened.call_args.args[0].data)
                        presented = json.loads(
                            payload["input"][1]["content"].split("\n", 1)[1]
                        )
                        self.assertEqual(
                            presented[label], db.history_label(field, value)
                        )

    def test_user_provided_names_and_identifiers_are_not_translated(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "जाँच करें।"}],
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
            ai.assist(
                {"status": "review", "applicant": "review", "reference": "review"},
                "review",
            )
            payload = json.loads(opened.call_args.args[0].data)
            presented = json.loads(payload["input"][1]["content"].split("\n", 1)[1])
            self.assertEqual(presented["प्रकरण का चरण"], "समीक्षा")
            self.assertEqual(presented["आवेदक"], "review")
            self.assertEqual(presented["प्रकरण संख्या"], "review")


if __name__ == "__main__":
    unittest.main()
