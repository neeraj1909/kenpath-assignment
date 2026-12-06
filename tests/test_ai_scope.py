"""The provider receives the case-chat scope boundary."""

import io
import json
import os
import unittest
from unittest.mock import patch

from app import ai


class ScopeInstructionTest(unittest.TestCase):
    def test_follow_up_sends_scope_rule_as_developer_instruction(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "डेमो जवाब"}],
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
            ai.assist({}, "intake", "भारत की राजधानी क्या है?")
        body = json.loads(opened.call_args.args[0].data)
        self.assertEqual(body["input"][0]["role"], "developer")
        self.assertIn("अगर प्रश्न असंबंधित है", body["input"][0]["content"])
        self.assertIn("भारत की राजधानी क्या है?", body["input"][1]["content"])
