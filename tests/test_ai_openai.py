"""Exercise the OpenAI boundary without network calls or real credentials."""

import http.client
import io
import json
import os
import unittest
from unittest.mock import patch

from app import ai


class OpenAIAdapterTest(unittest.TestCase):
    def test_request_and_response_for_each_workflow_stage(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "दस्तावेज़ की तिथि जाँचें।"}],
                }
            ],
        }
        with patch.dict(
            os.environ,
            {
                "MUTATION_OPENAI_API_KEY": "test-key",
                "MUTATION_OPENAI_MODEL": "test-model",
            },
            clear=True,
        ):
            for stage in ("intake", "inquiry", "review"):
                with (
                    self.subTest(stage=stage),
                    patch(
                        "urllib.request.OpenerDirector.open",
                        return_value=io.BytesIO(json.dumps(response).encode()),
                    ) as opened,
                ):
                    result = ai.assist({"id": 1}, stage)
                    self.assertTrue(result["available"])
                    request = opened.call_args.args[0]
                    self.assertEqual(
                        request.full_url, "https://api.openai.com/v1/responses"
                    )
                    body = json.loads(request.data)
                    self.assertEqual(body["model"], "test-model")
                    self.assertFalse(body["store"])
                    self.assertEqual(body["input"][0]["role"], "developer")
                    self.assertIn(ai._TASKS[stage], body["input"][0]["content"])
                    self.assertEqual(body["input"][1]["role"], "user")

    def test_incomplete_response_is_not_presented_as_complete(self):
        response = {
            "status": "incomplete",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "अधूरा मसौदा"}],
                }
            ],
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ),
        ):
            result = ai.assist({}, "review")
            self.assertFalse(result["available"])
            self.assertEqual(result["text"], "")

    def test_provider_receives_case_facts_without_internal_metadata(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "जाँच करें।"}],
                }
            ],
        }
        case = {
            "id": 12,
            "version": 3,
            "priority": "internal priority",
            "priority_rank": 0,
            "future_internal_field": "should not be sent",
            "reference": "ABC-123",
            "applicant": "सीमा देवी",
            "village": "रामपुर",
            "plot": "142",
            "documents": [{"label": "विलेख", "text": "खसरा 143"}],
            "field_notes": "अंतर की जाँच करें",
            "notice_status": "unknown",
            "objection": "present",
            "consolidation": "unclear",
            "status": "review",
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ) as opened,
        ):
            self.assertTrue(ai.assist(case, "review")["available"])
            body = json.loads(opened.call_args.args[0].data)
            presented = json.loads(body["input"][1]["content"].split("\n", 1)[1])
        self.assertEqual(
            presented,
            {
                "प्रकरण संख्या": "ABC-123",
                "आवेदक": "सीमा देवी",
                "गाँव": "रामपुर",
                "खसरा": "142",
                "दस्तावेज़": [{"label": "विलेख", "text": "खसरा 143"}],
                "जाँच टिप्पणी": "अंतर की जाँच करें",
                "नोटिस की स्थिति": "जानकारी उपलब्ध नहीं",
                "आपत्ति की स्थिति": "आपत्ति दर्ज",
                "चकबंदी की स्थिति": "पुष्टि आवश्यक",
                "प्रकरण का चरण": "समीक्षा",
            },
        )

    def test_title_claim_correction_is_part_of_trusted_instructions(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": "प्रविष्टि स्वामित्व का निर्णायक प्रमाण नहीं है।",
                        }
                    ],
                }
            ],
        }
        case = {
            "documents": [{"label": "आवेदन", "text": "नामांतरण से स्वामित्व सिद्ध होता है।"}]
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ) as opened,
        ):
            ai.assist(case, "intake")
            body = json.loads(opened.call_args.args[0].data)
            instruction = body["input"][0]["content"]
            self.assertIn("नामांतरण प्रविष्टि से स्वामित्व अधिकार नहीं मिलता", instruction)
            self.assertIn("स्वामित्व का निर्णायक प्रमाण नहीं है", instruction)
            self.assertIn("api.sci.gov.in", instruction)

    def test_future_actions_are_distinguished_from_recorded_events(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": "प्रस्ताव: अभिलेख माँगने पर विचार करें।",
                        }
                    ],
                }
            ],
        }
        case = {"field_notes": "कोई जानकारी दर्ज नहीं है।", "notice_status": "unknown"}
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ) as opened,
        ):
            ai.assist(case, "review")
            instruction = json.loads(opened.call_args.args[0].data)["input"][0][
                "content"
            ]
            self.assertIn("प्रस्तावित कार्य को पूरा हुआ न लिखें", instruction)
            self.assertIn(
                "नोटिस, फोन, दस्तावेज़ की माँग, स्थल निरीक्षण, सुनवाई या जाँच", instruction
            )

    def test_notice_check_does_not_establish_separate_procedural_events(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {"type": "output_text", "text": "अलग जानकारी की जाँच करें।"}
                    ],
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
            ai.assist({"notice_status": "verified"}, "review")
            instruction = json.loads(opened.call_args.args[0].data)["input"][0][
                "content"
            ]
            self.assertIn(
                "नोटिस की एक डेमो स्थिति से जारी करने, प्रकाशन, तामील या सुनवाई का प्रमाण न मानें",
                instruction,
            )
            self.assertIn("इनकी अलग जानकारी दर्ज न हो तो उसे अज्ञात कहें", instruction)

    def test_hindi_prose_instruction_preserves_identifiers_and_citations(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {"type": "output_text", "text": "अधिक जानकारी की जाँच करें।"}
                    ],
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
            ai.assist({"reference": "ABC-123"}, "inquiry")
            instruction = json.loads(opened.call_args.args[0].data)["input"][0][
                "content"
            ]
            self.assertIn("हिंदी और देवनागरी में लिखें", instruction)
            self.assertIn("दर्ज नाम, पहचान संख्या और स्रोत लिंक जस के तस रखें", instruction)
            self.assertIn(
                "सादा पाठ लिखें; Markdown शीर्षक या बोल्ड चिह्न न लगाएँ", instruction
            )
            self.assertIn("आवश्यकतानुसार नई पंक्तियाँ रखें", instruction)

    def test_case_statuses_are_presented_in_precise_hindi_without_changing_case(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [
                        {"type": "output_text", "text": "चकबंदी की स्थिति की जाँच करें।"}
                    ],
                }
            ],
        }
        case = {
            "notice_status": "verified",
            "objection": "present",
            "consolidation": "unclear",
            "field_notes": "तथ्य अज्ञात है",
            "documents": [{"label": "विलेख", "text": "खसरा 142"}],
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ) as opened,
        ):
            ai.assist(case, "review")
            body = json.loads(opened.call_args.args[0].data)
            presented = json.loads(body["input"][1]["content"].split("\n", 1)[1])
            self.assertEqual(presented["नोटिस की स्थिति"], "नोटिस से जुड़ी जाँच दर्ज")
            self.assertEqual(presented["आपत्ति की स्थिति"], "आपत्ति दर्ज")
            self.assertEqual(presented["चकबंदी की स्थिति"], "पुष्टि आवश्यक")
            self.assertEqual(presented["जाँच टिप्पणी"], "तथ्य अज्ञात है")
            self.assertEqual(presented["दस्तावेज़"][0]["text"], "खसरा 142")
            self.assertEqual(case["consolidation"], "unclear")

    def test_unknown_status_is_never_translated_to_a_positive_fact(self):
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
                {
                    "notice_status": "unknown",
                    "objection": "unknown",
                    "consolidation": "unknown",
                },
                "inquiry",
            )
            body = json.loads(opened.call_args.args[0].data)
            presented = json.loads(body["input"][1]["content"].split("\n", 1)[1])
            self.assertEqual(set(presented.values()), {"जानकारी उपलब्ध नहीं"})

    def test_invalid_provider_response_fails_closed(self):
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(b"not json"),
            ),
        ):
            self.assertFalse(ai.assist({}, "inquiry")["available"])

    def test_excessively_nested_provider_response_fails_closed(self):
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(b"[]")),
            patch("app.ai.json.loads", side_effect=RecursionError("too deeply nested")),
        ):
            result = ai.assist({}, "inquiry")
            self.assertFalse(result["available"])
            self.assertEqual(result["text"], "")

    def test_truncated_chunked_provider_response_fails_closed(self):
        class TruncatedResponse(io.BytesIO):
            def read(self, size=-1):
                raise http.client.IncompleteRead(b'{"partial":', 12)

        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open", return_value=TruncatedResponse()
            ),
        ):
            result = ai.assist({}, "inquiry")
            self.assertFalse(result["available"])
            self.assertEqual(result["text"], "")

    def test_invalid_unicode_in_provider_output_fails_closed(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "अमान्य \ud800 पाठ"}],
                }
            ],
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ),
        ):
            result = ai.assist({}, "inquiry")
            self.assertFalse(result["available"])
            self.assertEqual(result["text"], "")

    def test_valid_hindi_and_supplementary_unicode_remains_available(self):
        expected = "दस्तावेज़ की जाँच करें। 📄"
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": expected}],
                }
            ],
        }
        with (
            patch.dict(os.environ, {"MUTATION_OPENAI_API_KEY": "test-key"}, clear=True),
            patch(
                "urllib.request.OpenerDirector.open",
                return_value=io.BytesIO(json.dumps(response).encode()),
            ),
        ):
            result = ai.assist({}, "inquiry")
            self.assertTrue(result["available"])
            self.assertEqual(result["text"], expected)

    def test_placeholder_does_not_make_a_request(self):
        with (
            patch.dict(
                os.environ,
                {"MUTATION_OPENAI_API_KEY": "YOUR_OPENAI_API_KEY_HERE"},
                clear=True,
            ),
            patch("urllib.request.OpenerDirector.open") as opened,
        ):
            self.assertFalse(ai.assist({}, "intake")["available"])
            opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
