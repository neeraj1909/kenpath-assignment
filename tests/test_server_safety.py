"""Public demo limits must not depend on untrusted forwarding headers."""

import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class ServerSafetyTest(unittest.TestCase):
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

    def test_proxy_headers_are_not_trusted_by_uvicorn(self):
        with patch.object(server.uvicorn, "run") as run:
            server.main()
        self.assertFalse(run.call_args.kwargs["proxy_headers"])

    def test_forwarded_ip_cannot_evade_peer_login_limit(self):
        # A local tunnel connects every remote visitor from the same peer. An
        # untrusted request header must not let a caller rotate its limit key.
        for i in range(5):
            response = self.client.post(
                "/api/login",
                json={"username": "bad", "password": "bad"},
                headers={
                    "CF-Connecting-IP": f"198.51.100.{i + 1}",
                    "X-Forwarded-For": f"198.51.100.{i + 1}",
                },
            )
            self.assertEqual(response.status_code, 401)
        response = self.client.post(
            "/api/login",
            json={"username": "tester", "password": "secret"},
            headers={"CF-Connecting-IP": "203.0.113.1"},
        )
        self.assertEqual(response.status_code, 429)

    def test_failure_capacity_does_not_clear_existing_lockout(self):
        for i in range(5):
            self.assertEqual(
                self.client.post(
                    "/api/login", json={"username": "bad", "password": "bad"}
                ).status_code,
                401,
            )
        server.LOGIN_FAILURES.update(
            {f"peer-{i}": [server.time.monotonic()] for i in range(1024)}
        )
        other = TestClient(server.app, client=("new-peer", 1234))
        self.addCleanup(other.close)
        self.assertEqual(
            other.post(
                "/api/login", json={"username": "bad", "password": "bad"}
            ).status_code,
            429,
        )
        self.assertEqual(
            self.client.post(
                "/api/login", json={"username": "tester", "password": "secret"}
            ).status_code,
            429,
        )

    def test_assistance_is_bounded_and_cookie_is_app_specific(self):
        login = self.client.post(
            "/api/login", json={"username": "tester", "password": "secret"}
        )
        self.assertIn("namantaran_session=", login.headers["set-cookie"])
        with (
            patch.object(server, "ASSIST_LIMIT", 2),
            patch.object(
                server.ai,
                "assist",
                return_value={"available": True, "text": "draft", "message": ""},
            ) as call,
        ):
            for _ in range(2):
                self.assertEqual(
                    self.client.post(
                        "/api/cases/1/assist", json={"stage": "intake"}
                    ).status_code,
                    200,
                )
            self.assertEqual(
                self.client.post(
                    "/api/cases/1/assist", json={"stage": "intake"}
                ).status_code,
                429,
            )
            self.assertEqual(call.call_count, 2)

    def test_assistance_concurrency_limit_recovers_after_completion(self):
        self.client.post(
            "/api/login", json={"username": "tester", "password": "secret"}
        )
        started = threading.Event()
        release = threading.Event()

        def slow_assist(*args):
            started.set()
            release.wait(timeout=5)
            return {"available": True, "text": "draft", "message": ""}

        with (
            patch.object(server, "ASSIST_CONCURRENCY", 1),
            patch.object(server.ai, "assist", side_effect=slow_assist),
        ):
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(
                    self.client.post, "/api/cases/1/assist", json={"stage": "intake"}
                )
                try:
                    self.assertTrue(started.wait(timeout=3))
                    self.assertEqual(
                        self.client.post(
                            "/api/cases/1/assist", json={"stage": "intake"}
                        ).status_code,
                        429,
                    )
                finally:
                    release.set()
                self.assertEqual(first.result(timeout=3).status_code, 200)
                self.assertEqual(
                    self.client.post(
                        "/api/cases/1/assist", json={"stage": "intake"}
                    ).status_code,
                    200,
                )


if __name__ == "__main__":
    unittest.main()
