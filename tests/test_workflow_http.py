"""Exercise the local HTTP boundary and persisted case history with demo data."""

import http.cookiejar
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request


class WorkflowHTTPTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.env = {
            **os.environ,
            "APP_DB_PATH": os.path.join(self.temp.name, "demo.sqlite"),
            "APP_PORT": str(self.port),
            "APP_USERNAME": "tester",
            "APP_PASSWORD": "test-only-password",
            "MUTATION_OLLAMA_MODEL": "",
            "MUTATION_OPENAI_API_KEY": "",
        }
        self.base = f"http://127.0.0.1:{self.port}"
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.process = None
        self.addCleanup(self.stop_server)
        self.start_server()

    def start_server(self):
        self.stderr = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            [sys.executable, "-m", "app.server"],
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=self.stderr,
        )
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                self.fail("server exited before listening: " + self.server_error())
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=0.1):
                    return
            except OSError:
                time.sleep(0.05)
        self.process.terminate()
        self.process.wait(timeout=5)
        self.fail("server did not start: " + self.server_error())

    def server_error(self):
        self.stderr.seek(0)
        message = self.stderr.read(8192).decode(errors="replace")
        # Avoid disclosing inherited credentials in failure diagnostics.
        for key, value in self.env.items():
            if value and any(
                part in key.upper() for part in ("KEY", "TOKEN", "PASSWORD", "SECRET")
            ):
                message = message.replace(value, "[redacted]")
        return message

    def stop_server(self):
        if self.process:
            if self.process.poll() is None:
                self.process.terminate()
                self.process.wait(timeout=5)
            self.stderr.close()
            self.process = None

    def request(self, path, payload=None, headers=None):
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(
            self.base + path,
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        try:
            with self.opener.open(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_explicit_decision_is_atomic_and_history_survives_restart(self):
        status, _ = self.request("/api/cases/1")
        self.assertEqual(status, 401)
        status, _ = self.request(
            "/api/login", {"username": "tester", "password": "test-only-password"}
        )
        self.assertEqual(status, 200)
        status, initial = self.request("/api/cases/1")
        self.assertEqual(status, 200)
        case = initial["case"]
        self.assertEqual(case["status"], "intake")
        self.assertEqual(case["notice_status"], "unknown")
        self.assertEqual(case["objection"], "unknown")
        self.assertEqual(case["consolidation"], "unknown")
        status, assistance = self.request("/api/cases/1/assist", {"stage": "intake"})
        self.assertEqual(status, 200)
        self.assertFalse(assistance["available"])
        self.assertEqual(assistance["text"], "")
        _, after_assistance = self.request("/api/cases/1")
        self.assertEqual(after_assistance, initial)
        status, queue = self.request("/api/cases")
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in queue["cases"][:2]], [2, 3])
        self.assertTrue(all(item["priority"] for item in queue["cases"]))
        version = case["version"]
        status, inquiry = self.request(
            "/api/cases/1/transition",
            {"version": version, "action": "advance", "reason": ""},
        )
        self.assertEqual(status, 200)
        self.assertEqual(inquiry["case"]["status"], "inquiry")
        status, _ = self.request(
            "/api/cases/1/transition",
            {"version": version, "action": "advance", "reason": ""},
        )
        self.assertEqual(status, 409)
        status, after_stale = self.request("/api/cases/1")
        self.assertEqual(after_stale["case"]["version"], inquiry["case"]["version"])
        self.assertEqual(len(after_stale["events"]), len(inquiry["events"]))
        status, review = self.request(
            "/api/cases/1/transition",
            {
                "version": inquiry["case"]["version"],
                "action": "advance",
                "reason": "",
                "notice_status": "verified",
                "objection": "none",
                "consolidation": "clear",
                "field_notes": "कृत्रिम उदाहरण: अभिलेख देखे।",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(review["case"]["status"], "review")
        status, decided = self.request(
            "/api/cases/1/transition",
            {
                "version": review["case"]["version"],
                "action": "approve",
                "reason": "दस्तावेज़ की जाँच पूरी।",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(decided["case"]["status"], "approved")
        _, queue = self.request("/api/cases")
        self.assertEqual(queue["cases"][-1]["id"], 1)
        self.assertGreater(len(decided["events"]), len(initial["events"]))
        self.stop_server()
        self.start_server()
        # Sessions may be in memory, so log in again after restart.
        self.request(
            "/api/login", {"username": "tester", "password": "test-only-password"}
        )
        status, restored = self.request("/api/cases/1")
        self.assertEqual(status, 200)
        self.assertEqual(restored["case"]["status"], "approved")
        self.assertEqual(restored["case"]["version"], decided["case"]["version"])
        self.assertEqual(restored["events"], decided["events"])
        status, _ = self.request("/api/logout", {})
        self.assertEqual(status, 200)
        status, _ = self.request("/api/cases/1")
        self.assertEqual(status, 401)

    def test_login_throttles_repeated_wrong_passwords(self):
        for _ in range(5):
            status, _ = self.request(
                "/api/login", {"username": "tester", "password": "wrong"}
            )
            self.assertEqual(status, 401)
        status, _ = self.request(
            "/api/login", {"username": "tester", "password": "test-only-password"}
        )
        self.assertEqual(status, 429)

    def test_unresolved_case_cannot_be_approved_and_can_be_returned(self):
        status, _ = self.request(
            "/api/login",
            {"username": "tester", "password": "test-only-password"},
            {"Origin": "http://attacker.invalid"},
        )
        self.assertEqual(status, 403)
        self.request(
            "/api/login", {"username": "tester", "password": "test-only-password"}
        )
        _, initial = self.request("/api/cases/1")
        status, inquiry = self.request(
            "/api/cases/1/transition",
            {"version": initial["case"]["version"], "action": "advance", "reason": ""},
        )
        self.assertEqual(status, 200)
        status, review = self.request(
            "/api/cases/1/transition",
            {"version": inquiry["case"]["version"], "action": "advance", "reason": ""},
        )
        self.assertEqual(status, 200)
        status, _ = self.request(
            "/api/cases/1/transition",
            {
                "version": review["case"]["version"],
                "action": "approve",
                "reason": "मंजूर",
            },
        )
        self.assertIn(status, (400, 409))
        _, unchanged = self.request("/api/cases/1")
        self.assertEqual(unchanged["case"]["version"], review["case"]["version"])
        self.assertEqual(unchanged["events"], review["events"])
        status, returned = self.request(
            "/api/cases/1/transition",
            {
                "version": review["case"]["version"],
                "action": "return",
                "reason": "सूचना की स्थिति जाँचें।",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(returned["case"]["status"], "inquiry")
        self.assertEqual(len(returned["events"]), len(review["events"]) + 1)
        status, checked = self.request(
            "/api/cases/1/transition",
            {
                "version": returned["case"]["version"],
                "action": "advance",
                "notice_status": "verified",
                "objection": "none",
                "consolidation": "clear",
            },
        )
        self.assertEqual(status, 200)
        status, rejected = self.request(
            "/api/cases/1/transition",
            {
                "version": checked["case"]["version"],
                "action": "reject",
                "reason": "अभिलेख मेल नहीं खाते।",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(rejected["case"]["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
