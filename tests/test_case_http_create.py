"""HTTP validation and persistence for editable fictional cases."""

import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class CaseCreationHttpTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(
            os.environ,
            {
                "APP_USERNAME": "tester",
                "APP_PASSWORD": "secret",
                "APP_DB_PATH": self.temp.name + "/demo.sqlite",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.data = {
            "fictional_acknowledged": True,
            "applicant": "कल्पना",
            "village": "रामपुर",
            "deed_plot": "12",
            "record_plot": "13",
            "registration_date": "2026-01-10",
        }

    def test_requires_login_and_valid_bounded_data(self):
        self.assertEqual(
            self.client.post("/api/cases", json=self.data).status_code, 401
        )
        self.client.post(
            "/api/login", json={"username": "tester", "password": "secret"}
        )
        for update in (
            {"fictional_acknowledged": False},
            {"applicant": ""},
            {"village": "x" * 201},
            {"registration_date": "2026-02-30"},
            {"deed_plot": "", "record_plot": ""},
            {"surprise": "value"},
            {"seller": None},
        ):
            with self.subTest(update=update):
                self.assertEqual(
                    self.client.post(
                        "/api/cases", json={**self.data, **update}
                    ).status_code,
                    400,
                )
        response = self.client.post("/api/cases", json=self.data)
        self.assertEqual(response.status_code, 201)
        detail = response.json()
        self.assertEqual(detail["case"]["deed_plot"], "12")
        self.assertEqual(detail["case"]["record_plot"], "13")
        self.assertEqual(detail["events"][-1]["actor"], "tester")
        self.assertEqual(
            self.client.get("/api/cases/" + str(detail["case"]["id"])).json(), detail
        )
        self.assertEqual(self.client.post("/api/demo/cases", json={}).status_code, 201)


if __name__ == "__main__":
    unittest.main()
