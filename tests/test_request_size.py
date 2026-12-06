"""Exercise bounded UTF-8/JSON requests over the actual local HTTP server."""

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
from http.cookiejar import CookieJar


class RequestSizeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        environment = {
            **os.environ,
            "APP_DB_PATH": os.path.join(self.tmp.name, "cases.sqlite"),
            "APP_PORT": str(port),
            "APP_USERNAME": "test",
            "APP_PASSWORD": "test-password",
            "MUTATION_OPENAI_API_KEY": "",
            "MUTATION_OLLAMA_MODEL": "",
        }
        self.env = environment
        self.stderr = tempfile.TemporaryFile()
        self.addCleanup(self.stderr.close)
        self.process = subprocess.Popen(
            [sys.executable, "-m", "app.server"],
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=self.stderr,
        )
        self.addCleanup(self.stop_server)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                self.fail("server exited before listening: " + self.server_error())
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            self.stop_server()
            self.fail("server did not start: " + self.server_error())
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(CookieJar())
        )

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
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=5)

    def post(self, path, body):
        data = json.dumps(body, ensure_ascii=True).encode("ascii")
        req = urllib.request.Request(
            self.base + path, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with self.opener.open(req, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_valid_hindi_fields_fit_but_oversized_request_is_rejected(self):
        self.assertEqual(
            self.post("/api/login", {"username": "test", "password": "test-password"})[
                0
            ],
            200,
        )
        status, moved = self.post(
            "/api/cases/1/transition", {"version": 0, "action": "advance"}
        )
        self.assertEqual(status, 200)
        body = {
            "version": moved["case"]["version"],
            "action": "save",
            "field_notes": "क" * 5000,
            "reason": "ख" * 2000,
        }
        self.assertGreater(
            len(json.dumps(body, ensure_ascii=True).encode("ascii")), 16384
        )
        status, saved = self.post("/api/cases/1/transition", body)
        self.assertEqual(status, 200)
        self.assertEqual(saved["case"]["field_notes"], "क" * 5000)
        # Escaped supplementary Unicode uses a surrogate pair (12 ASCII bytes)
        # per character, the largest JSON encoding of a valid code point.
        status, saved = self.post(
            "/api/cases/1/transition",
            {
                "version": saved["case"]["version"],
                "action": "save",
                "field_notes": "🟢" * 5000,
                "reason": "🟡" * 2000,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(saved["case"]["field_notes"], "🟢" * 5000)
        before = saved["case"]["version"]
        status, _ = self.post(
            "/api/cases/1/transition",
            {"version": before, "action": "save", "field_notes": "क" * 20000},
        )
        self.assertEqual(status, 400)
        with self.opener.open(self.base + "/api/cases/1", timeout=5) as response:
            self.assertEqual(json.load(response)["case"]["version"], before)


if __name__ == "__main__":
    unittest.main()
