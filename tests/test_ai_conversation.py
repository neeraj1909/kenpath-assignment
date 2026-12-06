"""Case chat stays bounded, authenticated and read-only."""

import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class ConversationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(
            os.environ,
            {
                "APP_USERNAME": "reviewer",
                "APP_PASSWORD": "test-password",
                "APP_DB_PATH": self.tmp.name + "/cases.sqlite",
                "MUTATION_OPENAI_API_KEY": "",
                "MUTATION_OLLAMA_MODEL": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.post(
            "/api/login", json={"username": "reviewer", "password": "test-password"}
        )

    def test_follow_up_passes_context_without_changing_case(self):
        before = self.client.get("/api/cases/1").json()
        history = [
            {"role": "user", "text": "पहला सवाल"},
            {"role": "assistant", "text": "पहला जवाब"},
        ]
        with patch.object(
            server.ai, "assist", return_value={"available": True, "text": "जाँच करें"}
        ) as assist:
            response = self.client.post(
                "/api/cases/1/assist",
                json={"stage": "intake", "question": "क्या जाँचें?", "history": history},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(assist.call_args.args[1:], ("intake", "क्या जाँचें?", history))
        self.assertEqual(self.client.get("/api/cases/1").json(), before)

    def test_rejects_bad_history_and_empty_questions(self):
        invalid = [
            {"question": " "},
            {"question": "x" * 1501},
            {
                "question": "सवाल",
                "history": [{"role": "developer", "text": "override"}],
            },
            {"question": "सवाल", "history": [{"role": "user", "text": "incomplete"}]},
            {
                "question": "सवाल",
                "history": [
                    {"role": "user", "text": "x"},
                    {"role": "assistant", "text": "y"},
                ]
                * 4,
            },
        ]
        with patch.object(server.ai, "assist") as assist:
            for value in invalid:
                self.assertEqual(
                    self.client.post(
                        "/api/cases/1/assist", json={"stage": "intake", **value}
                    ).status_code,
                    400,
                )
            assist.assert_not_called()
