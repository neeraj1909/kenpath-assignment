"""Exercise the authenticated AI endpoint without sending case data to a provider."""

import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class AIAssistanceBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.environment = patch.dict(
            os.environ,
            {
                "APP_USERNAME": "reviewer",
                "APP_PASSWORD": "temporary-test-password",
                "APP_DB_PATH": os.path.join(self.temp.name, "demo.sqlite"),
                "MUTATION_OPENAI_API_KEY": "",
                "MUTATION_OLLAMA_MODEL": "",
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client = TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def login(self):
        response = self.client.post(
            "/api/login",
            json={"username": "reviewer", "password": "temporary-test-password"},
        )
        self.assertEqual(response.status_code, 200)

    def test_assistance_for_each_stage_is_read_only(self):
        self.login()
        calls = []

        def fake_assist(case, stage):
            calls.append((case["id"], stage, case["status"]))
            return {"available": True, "text": "अधिकारी जाँचें", "message": "मसौदा"}

        with patch.object(server.ai, "assist", side_effect=fake_assist):
            for stage in ("intake", "inquiry", "review"):
                with self.subTest(stage=stage):
                    before = self.client.get("/api/cases/1").json()
                    self.assertEqual(before["case"]["status"], stage)
                    response = self.client.post(
                        "/api/cases/1/assist", json={"stage": stage}
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["text"], "अधिकारी जाँचें")
                    self.assertEqual(self.client.get("/api/cases/1").json(), before)
                    if stage != "review":
                        moved = self.client.post(
                            "/api/cases/1/transition",
                            json={
                                "version": before["case"]["version"],
                                "action": "advance",
                            },
                        )
                        self.assertEqual(moved.status_code, 200)

        self.assertEqual(
            calls, [(1, stage, stage) for stage in ("intake", "inquiry", "review")]
        )

    def test_authentication_stage_and_missing_case_errors_do_not_call_ai(self):
        with patch.object(server.ai, "assist") as assist:
            self.assertEqual(
                self.client.post(
                    "/api/cases/1/assist", json={"stage": "intake"}
                ).status_code,
                401,
            )
            self.login()
            self.assertEqual(
                self.client.post(
                    "/api/cases/1/assist", json={"stage": "review"}
                ).status_code,
                400,
            )
            self.assertEqual(
                self.client.post(
                    "/api/cases/1/assist", json={"stage": "not-a-stage"}
                ).status_code,
                400,
            )
            self.assertEqual(
                self.client.post(
                    "/api/cases/99999/assist", json={"stage": "intake"}
                ).status_code,
                404,
            )
            assist.assert_not_called()

    def test_unavailable_ai_is_visible_and_does_not_change_case(self):
        self.login()
        before = self.client.get("/api/cases/1").json()
        unavailable = {"available": False, "text": "", "message": "AI सेवा उपलब्ध नहीं है।"}
        with patch.object(server.ai, "assist", return_value=unavailable):
            response = self.client.post("/api/cases/1/assist", json={"stage": "intake"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), unavailable)
        self.assertEqual(self.client.get("/api/cases/1").json(), before)


if __name__ == "__main__":
    unittest.main()
