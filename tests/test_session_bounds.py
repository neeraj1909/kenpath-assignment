"""Bound the in-memory reviewer sessions without evicting active users."""

import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class SessionBoundsTest(unittest.TestCase):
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
        self.limit = patch.object(server, "SESSION_LIMIT", 2, create=True)
        self.limit.start()
        self.addCleanup(self.limit.stop)
        self.client = TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def login(self):
        return self.client.post(
            "/api/login", json={"username": "tester", "password": "secret"}
        )

    def test_capacity_fails_closed_without_evicting_active_sessions(self):
        self.assertEqual(self.login().status_code, 200)
        first = self.client.cookies.get(server.SESSION_COOKIE)
        self.client.cookies.clear()
        self.assertEqual(self.login().status_code, 200)
        second = self.client.cookies.get(server.SESSION_COOKIE)
        self.client.cookies.clear()
        self.assertEqual(self.login().status_code, 429)
        self.assertEqual(set(server.SESSIONS), {first, second})
        self.client.cookies.set(server.SESSION_COOKIE, first)
        self.assertEqual(self.client.get("/api/cases").status_code, 200)
        # A current reviewer can rotate their own cookie even at capacity.
        self.assertEqual(self.login().status_code, 200)
        self.assertIn(second, server.SESSIONS)
        self.assertEqual(len(server.SESSIONS), 2)

    def test_expired_abandoned_sessions_are_pruned_on_login(self):
        server.SESSIONS["expired"] = server.time.monotonic() - 1
        server.SESSIONS["still-active"] = server.time.monotonic() + 100
        self.assertEqual(self.login().status_code, 200)
        self.assertNotIn("expired", server.SESSIONS)
        self.assertIn("still-active", server.SESSIONS)
        self.assertEqual(len(server.SESSIONS), 2)
