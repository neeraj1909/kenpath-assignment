"""Verify Jinja delivery and same-origin requests under an ASGI prefix."""

import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import server


class JinjaRenderTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.environment = patch.dict(
            "os.environ",
            {
                "APP_USERNAME": "tester",
                "APP_PASSWORD": "test-only-password",
                "APP_DB_PATH": self.temp.name + "/demo.sqlite",
                "APP_ALLOWED_ORIGIN": "",
                "MUTATION_OPENAI_API_KEY": "",
                "MUTATION_OLLAMA_MODEL": "",
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_root_and_index_are_rendered_with_external_assets(self):
        with TestClient(server.app) as client:
            for path in ("/", "/index.html"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn('data-root-path=""', response.text)
                    self.assertIn('href="/style.css"', response.text)
                    self.assertIn('src="/app.js"', response.text)
                    self.assertIn(
                        "script-src 'self'", response.headers["content-security-policy"]
                    )
                    self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(client.get("/style.css").status_code, 200)
            self.assertEqual(client.get("/app.js").status_code, 200)
            self.assertEqual(client.get("/missing").status_code, 404)

    def test_prefix_render_assets_and_origin_checked_login(self):
        with TestClient(server.app, root_path="/preview") as client:
            response = client.get("/preview/")
            self.assertEqual(response.status_code, 200)
            self.assertIn('data-root-path="/preview"', response.text)
            self.assertIn('href="/preview/style.css"', response.text)
            self.assertIn('src="/preview/app.js"', response.text)
            self.assertEqual(client.get("/preview/style.css").status_code, 200)
            self.assertEqual(client.get("/preview/app.js").status_code, 200)
            login = client.post(
                "/preview/api/login",
                json={
                    "username": "tester",
                    "password": "test-only-password",
                },
                headers={"Origin": "http://testserver"},
            )
            self.assertEqual(login.status_code, 200)
            self.assertEqual(client.get("/preview/api/cases").status_code, 200)
            denied = client.post(
                "/preview/api/logout",
                json={},
                headers={"Origin": "https://other.example"},
            )
            self.assertEqual(denied.status_code, 403)

    def test_root_path_is_escaped_in_template(self):
        with TestClient(server.app, root_path='/prefix"><script>') as client:
            response = client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIn(
                'data-root-path="/prefix&#34;&gt;&lt;script&gt;"', response.text
            )
            self.assertNotIn('data-root-path="/prefix"><script>"', response.text)


if __name__ == "__main__":
    unittest.main()
