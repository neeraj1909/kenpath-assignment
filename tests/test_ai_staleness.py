"""Concurrent case changes must not return an obsolete AI draft as current."""

import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class StaleAIDraftTest(unittest.TestCase):
    def test_changed_case_discards_in_flight_draft(self):
        started = threading.Event()
        release = threading.Event()

        def delayed_assistance(case, stage):
            started.set()
            if not release.wait(timeout=5):
                raise TimeoutError("test did not release AI request")
            return {"available": True, "text": "पुराना मसौदा", "message": "मसौदा"}

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(
                os.environ,
                {
                    "APP_USERNAME": "reviewer",
                    "APP_PASSWORD": "temporary-test-password",
                    "APP_DB_PATH": os.path.join(directory, "demo.sqlite"),
                    "MUTATION_OPENAI_API_KEY": "",
                    "MUTATION_OLLAMA_MODEL": "",
                },
            ),
            patch.object(server.ai, "assist", side_effect=delayed_assistance),
            TestClient(server.app) as client,
        ):
            self.assertEqual(
                client.post(
                    "/api/login",
                    json={
                        "username": "reviewer",
                        "password": "temporary-test-password",
                    },
                ).status_code,
                200,
            )
            before = client.get("/api/cases/1").json()
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    client.post, "/api/cases/1/assist", json={"stage": "intake"}
                )
                try:
                    self.assertTrue(started.wait(timeout=5))
                    changed = client.post(
                        "/api/cases/1/transition",
                        json={
                            "version": before["case"]["version"],
                            "action": "advance",
                        },
                    )
                    self.assertEqual(changed.status_code, 200)
                finally:
                    release.set()
                response = future.result(timeout=5)
            self.assertEqual(response.status_code, 409)
            self.assertNotIn("text", response.json())
            self.assertEqual(client.get("/api/cases/1").json(), changed.json())


if __name__ == "__main__":
    unittest.main()
