"""Exercise invalid Unicode, extreme IDs, and nested JSON at the HTTP boundary."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class InvalidInputsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(
            os.environ,
            {
                "APP_USERNAME": "reviewer",
                "APP_PASSWORD": "temporary-password",
                "APP_DB_PATH": os.path.join(self.tmp.name, "db.sqlite"),
                "MUTATION_OPENAI_API_KEY": "",
                "MUTATION_OLLAMA_MODEL": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(server.app, raise_server_exceptions=False)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def post_json(self, path, body):
        return self.client.post(
            path,
            content=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )

    def login(self):
        return self.post_json(
            "/api/login", {"username": "reviewer", "password": "temporary-password"}
        )

    def test_bad_unicode_rejected_at_every_json_level_without_writes(self):
        malformed = "\ud800"
        for body in (
            {"username": malformed, "password": "temporary-password"},
            {
                "username": "reviewer",
                "password": "temporary-password",
                "extra": [{malformed: "x"}],
            },
        ):
            with self.subTest(body=repr(body)):
                self.assertEqual(self.post_json("/api/login", body).status_code, 400)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(
            self.post_json(
                "/api/cases/1/transition", {"version": 0, "action": "advance"}
            ).status_code,
            200,
        )
        before = self.client.get("/api/cases/1").json()
        for field in ("field_notes", "reason"):
            body = {
                "version": before["case"]["version"],
                "action": "save",
                field: malformed,
            }
            self.assertEqual(
                self.post_json("/api/cases/1/transition", body).status_code, 400
            )
            self.assertEqual(self.client.get("/api/cases/1").json(), before)
        # Valid Hindi must remain accepted.
        self.assertEqual(
            self.post_json(
                "/api/cases/1/transition",
                {
                    "version": before["case"]["version"],
                    "action": "save",
                    "field_notes": "जाँच दर्ज 😀",
                },
            ).status_code,
            200,
        )

    def test_deeply_nested_json_is_rejected_without_server_error(self):
        raw = b'{"extra":' + b"[" * 1200 + b"0" + b"]" * 1200 + b"}"
        response = self.client.post(
            "/api/login", content=raw, headers={"Content-Type": "application/json"}
        )
        self.assertEqual(response.status_code, 400)

    def test_case_ids_outside_sqlite_range_are_client_errors(self):
        self.assertEqual(self.login().status_code, 200)
        for case_id in (
            "0",
            "-9223372036854775809",
            "9223372036854775808",
            "invalid-case",
        ):
            for suffix in ("", "/transition", "/assist"):
                with self.subTest(case_id=case_id, suffix=suffix):
                    path = f"/api/cases/{case_id}{suffix}"
                    response = (
                        self.client.get(path)
                        if not suffix
                        else self.post_json(path, {})
                    )
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.json(), {"error": "अनुरोध सही नहीं है।"})
        self.assertEqual(
            self.client.get("/api/cases/9223372036854775807").status_code, 404
        )


if __name__ == "__main__":
    unittest.main()
