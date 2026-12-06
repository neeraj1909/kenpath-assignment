"""OAuth browser binding and signed identity checks without a Google account."""

import os
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey

from app import google_auth, server


class GoogleAuthTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(
            os.environ,
            {
                "APP_USERNAME": "tester",
                "APP_PASSWORD": "secret",
                "APP_DB_PATH": self.temp.name + "/demo.sqlite",
                "APP_ALLOWED_ORIGIN": "https://demo.example",
                "APP_COOKIE_SECURE": "1",
                "GOOGLE_CLIENT_ID": "client-id",
                "GOOGLE_CLIENT_SECRET": "dummy-secret",
                "GOOGLE_REDIRECT_URI": "https://demo.example/auth/google/callback",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(
            server.app, base_url="https://demo.example", follow_redirects=False
        )
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def start(self):
        response = self.client.get("/auth/google/start")
        self.assertEqual(response.status_code, 302)
        self.assertIn("samesite=lax", response.headers["set-cookie"].lower())
        query = parse_qs(urlsplit(response.headers["location"]).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        return query["state"][0]

    def test_password_remains_and_provider_disabled_without_secret(self):
        with patch.dict(os.environ, {"GOOGLE_CLIENT_SECRET": ""}):
            self.assertFalse(
                self.client.get("/api/auth/config").json()["google_enabled"]
            )
            self.assertEqual(self.client.get("/auth/google/start").status_code, 503)
        self.assertEqual(
            self.client.post(
                "/api/login", json={"username": "tester", "password": "secret"}
            ).status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/cases").status_code, 200)

    def test_bound_single_use_state_session_and_actor(self):
        state = self.start()
        with patch.object(
            google_auth, "exchange", AsyncMock(return_value=True)
        ) as exchange:
            response = self.client.get(
                "/auth/google/callback", params={"state": state, "code": "one"}
            )
            self.assertEqual(response.status_code, 303)
            self.assertIn(
                "samesite=strict", response.headers.get("set-cookie", "").lower()
            )
            self.assertEqual(self.client.get("/api/cases").status_code, 200)
            created = self.client.post("/api/demo/cases", json={}).json()
            self.assertRegex(created["events"][-1]["actor"], r"^Google-[0-9a-f]{8}$")
            self.assertEqual(
                self.client.get(
                    "/auth/google/callback", params={"state": state, "code": "one"}
                ).status_code,
                400,
            )
            self.assertEqual(exchange.await_count, 1)

    def test_wrong_state_missing_cookie_cancel_and_expiry_fail_closed(self):
        state = self.start()
        self.assertEqual(
            self.client.get(
                "/auth/google/callback", params={"state": "wrong", "code": "one"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get(
                "/auth/google/callback", params={"state": state, "code": "one"}
            ).status_code,
            400,
        )
        state = self.start()
        self.assertEqual(
            self.client.get(
                "/auth/google/callback",
                params={"state": state, "error": "access_denied"},
            ).status_code,
            400,
        )
        state = self.start()
        for entry in google_auth.TRANSACTIONS.values():
            entry["expires"] = time.monotonic() - 1
        self.assertEqual(
            self.client.get(
                "/auth/google/callback", params={"state": state, "code": "one"}
            ).status_code,
            400,
        )
        state = self.start()
        self.client.cookies.clear()
        self.assertEqual(
            self.client.get(
                "/auth/google/callback", params={"state": state, "code": "one"}
            ).status_code,
            400,
        )

    def test_valid_and_invalid_signed_claims(self):
        key = RSAKey.generate_key(parameters={"kid": "example"}, auto_kid=False)
        keys = KeySet.import_key_set({"keys": [key.as_dict()]})
        now = int(time.time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": "client-id",
            "exp": now + 60,
            "iat": now,
            "sub": "12345",
            "nonce": "random",
        }

        def validate(**changes):
            token = jwt.encode(
                {"alg": "RS256", "kid": "example"}, {**claims, **changes}, key
            )
            return google_auth.validate_token(token, keys, "client-id", "random")

        self.assertTrue(validate())
        for change in (
            {"iss": "https://evil.example"},
            {"aud": "wrong"},
            {"exp": now - 20},
            {"nonce": "wrong"},
            {"sub": "not-numeric"},
            {"aud": ["client-id", "other"], "azp": "other"},
        ):
            self.assertIsNone(validate(**change))
        other = RSAKey.generate_key(parameters={"kid": "example"})
        self.assertIsNone(
            google_auth.validate_token(
                jwt.encode({"alg": "RS256", "kid": "example"}, claims, other),
                keys,
                "client-id",
                "random",
            )
        )

    def test_bad_origin_or_insecure_cookie_disables_google(self):
        with patch.dict(
            os.environ,
            {"GOOGLE_REDIRECT_URI": "https://evil.example/auth/google/callback"},
        ):
            self.assertFalse(google_auth.config())
        with patch.dict(os.environ, {"APP_COOKIE_SECURE": "0"}):
            self.assertFalse(google_auth.config())

    def test_full_transaction_table_evicts_oldest_and_new_start_works(self):
        with patch.object(google_auth, "LIMIT", 2):
            first = self.start()
            second = self.start()
            third = self.start()
            self.assertEqual(len(google_auth.TRANSACTIONS), 2)
            values = [entry["state"] for entry in google_auth.TRANSACTIONS.values()]
            self.assertNotIn(first, values)
            self.assertIn(second, values)
            self.assertIn(third, values)

    def test_server_disables_access_logs_to_keep_callback_secrets_private(self):
        with patch.object(server.uvicorn, "run") as run:
            server.main()
        self.assertFalse(run.call_args.kwargs["access_log"])


if __name__ == "__main__":
    unittest.main()
