"""Fresh demo cases preserve the shared history and cannot grow without bound."""

import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db, server


class DemoCreationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = os.path.join(self.temp.name, "cases.sqlite3")
        self.environment = patch.dict(
            os.environ,
            {
                "APP_USERNAME": "reviewer",
                "APP_PASSWORD": "test-password",
                "APP_DB_PATH": self.path,
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client = TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def login(self):
        self.assertEqual(
            self.client.post(
                "/api/login", json={"username": "reviewer", "password": "test-password"}
            ).status_code,
            200,
        )

    def test_authentication_and_two_distinct_persistent_cases(self):
        self.assertEqual(self.client.post("/api/demo/cases", json={}).status_code, 401)
        self.login()
        original = self.client.get("/api/cases/1").json()
        created = [self.client.post("/api/demo/cases", json={}) for _ in range(2)]
        self.assertEqual([r.status_code for r in created], [201, 201])
        first, second = [r.json() for r in created]
        self.assertNotEqual(first["case"]["id"], second["case"]["id"])
        self.assertNotEqual(first["case"]["reference"], second["case"]["reference"])
        self.assertEqual(first["case"]["status"], "intake")
        self.assertEqual(first["case"]["notice_status"], "unknown")
        self.assertEqual(first["events"][0]["actor"], "reviewer")
        self.assertEqual(self.client.get("/api/cases/1").json(), original)
        db.initialize(self.path)
        self.assertEqual(
            self.client.get(f"/api/cases/{first['case']['id']}").json(), first
        )

    def test_case_and_initial_event_are_atomic(self):
        self.login()
        with closing(db.connect(self.path)) as conn:
            conn.execute(
                "CREATE TRIGGER fail_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'no event'); END"
            )
            conn.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            with closing(db.connect(self.path)) as conn:
                db.create_demo_case(conn, "reviewer")
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 3
            )

    def test_concurrent_requests_cannot_exceed_limit(self):
        def create():
            with closing(db.connect(self.path)) as conn:
                return db.create_demo_case(conn, "reviewer")

        with (
            patch.object(db, "DEMO_CASE_LIMIT", 5),
            ThreadPoolExecutor(max_workers=8) as pool,
        ):
            results = list(pool.map(lambda _: create(), range(8)))
        self.assertEqual(sum(r is not None for r in results), 2)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 5
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM events").fetchone()[0], 5
            )

    def test_http_limit_is_clear_and_payload_cannot_supply_real_data(self):
        self.login()
        self.assertEqual(
            self.client.post(
                "/api/demo/cases", json={"applicant": "other"}
            ).status_code,
            400,
        )
        with patch.object(db, "DEMO_CASE_LIMIT", 3):
            self.assertEqual(
                self.client.post("/api/demo/cases", json={}).status_code, 429
            )

    def test_entered_cases_are_distinct_and_persist_with_unknowns(self):
        cases = [
            {
                "applicant": "कल्पना",
                "village": "रामपुर",
                "deed_plot": "142",
                "record_plot": "143",
            },
            {
                "applicant": "काल्पनिक",
                "village": "सोनपुर",
                "deed_plot": "21",
                "seller": "क",
            },
        ]
        with closing(db.connect(self.path)) as conn:
            first, second = [db.create_case(conn, "reviewer", case) for case in cases]
        self.assertNotEqual(first["case"]["id"], second["case"]["id"])
        self.assertEqual(
            (first["case"]["deed_plot"], first["case"]["record_plot"]), ("142", "143")
        )
        self.assertEqual(first["case"]["plot_comparison"], "different")
        self.assertIn("गाटा संख्या में अंतर", first["case"]["priority"])
        self.assertEqual(first["case"]["plot"], "143")
        self.assertIsNone(second["case"]["record_plot"])
        self.assertEqual(second["case"]["plot_comparison"], "unknown")
        self.assertEqual(second["case"]["plot"], "21")
        self.assertEqual(first["events"][0]["actor"], "reviewer")
        db.initialize(self.path)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(db.detail(conn, first["case"]["id"]), first)

    def test_entered_creation_rolls_back_if_event_fails(self):
        with closing(db.connect(self.path)) as conn:
            conn.execute(
                "CREATE TRIGGER fail_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'no event'); END"
            )
            conn.commit()
            with self.assertRaises(sqlite3.IntegrityError):
                db.create_case(
                    conn,
                    "reviewer",
                    {"applicant": "नाम", "village": "ग्राम", "deed_plot": "1"},
                )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 3
            )

    def test_migration_of_legacy_database_preserves_case_and_history(self):
        legacy = os.path.join(self.temp.name, "legacy.sqlite3")
        with sqlite3.connect(legacy) as conn:
            conn.execute("""CREATE TABLE cases (id INTEGER PRIMARY KEY, reference TEXT NOT NULL,
                applicant TEXT NOT NULL, village TEXT NOT NULL, plot TEXT NOT NULL, status TEXT NOT NULL,
                priority TEXT NOT NULL, notice_status TEXT NOT NULL, objection TEXT NOT NULL,
                consolidation TEXT NOT NULL, documents TEXT NOT NULL, field_notes TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 0)""")
            conn.execute("""CREATE TABLE events (id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
                created_at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL)""")
            conn.execute(
                "INSERT INTO cases VALUES (1,'old','नाम','ग्राम','142','intake','सामान्य','unknown','unknown','unknown','[]','',0)"
            )
            conn.execute(
                "INSERT INTO events VALUES (1,1,'2026-01-01','डेमो','created','पुरानी घटना')"
            )
        db.initialize(legacy)
        db.initialize(legacy)
        with closing(db.connect(legacy)) as conn:
            result = db.detail(conn, 1)
            self.assertEqual(result["case"]["plot"], "142")
            self.assertIsNone(result["case"]["deed_plot"])
            self.assertIsNone(result["case"]["record_plot"])
            self.assertEqual(result["case"]["plot_comparison"], "unknown")
            self.assertEqual(result["events"][0]["detail"], "पुरानी घटना")
            self.assertEqual(
                conn.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION
            )
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
