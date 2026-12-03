"""Fresh demo cases preserve the shared history and cannot grow without bound."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import db, server


class DemoCreationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = os.path.join(self.temp.name, 'cases.sqlite3')
        self.environment = patch.dict(os.environ, {'APP_USERNAME': 'reviewer',
            'APP_PASSWORD': 'test-password', 'APP_DB_PATH': self.path})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client = TestClient(server.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def login(self):
        self.assertEqual(self.client.post('/api/login', json={
            'username': 'reviewer', 'password': 'test-password'}).status_code, 200)

    def test_authentication_and_two_distinct_persistent_cases(self):
        self.assertEqual(self.client.post('/api/demo/cases', json={}).status_code, 401)
        self.login()
        original = self.client.get('/api/cases/1').json()
        created = [self.client.post('/api/demo/cases', json={}) for _ in range(2)]
        self.assertEqual([r.status_code for r in created], [201, 201])
        first, second = [r.json() for r in created]
        self.assertNotEqual(first['case']['id'], second['case']['id'])
        self.assertNotEqual(first['case']['reference'], second['case']['reference'])
        self.assertEqual(first['case']['status'], 'intake')
        self.assertEqual(first['case']['notice_status'], 'unknown')
        self.assertEqual(first['events'][0]['actor'], 'reviewer')
        self.assertEqual(self.client.get('/api/cases/1').json(), original)
        db.initialize(self.path)
        self.assertEqual(self.client.get(f"/api/cases/{first['case']['id']}").json(), first)

    def test_case_and_initial_event_are_atomic(self):
        self.login()
        with closing(db.connect(self.path)) as conn:
            conn.execute("CREATE TRIGGER fail_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'no event'); END")
            conn.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            with closing(db.connect(self.path)) as conn:
                db.create_demo_case(conn, 'reviewer')
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM cases').fetchone()[0], 3)

    def test_concurrent_requests_cannot_exceed_limit(self):
        def create():
            with closing(db.connect(self.path)) as conn:
                return db.create_demo_case(conn, 'reviewer')
        with patch.object(db, 'DEMO_CASE_LIMIT', 5), ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: create(), range(8)))
        self.assertEqual(sum(r is not None for r in results), 2)
        with closing(db.connect(self.path)) as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM cases').fetchone()[0], 5)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM events').fetchone()[0], 5)

    def test_http_limit_is_clear_and_payload_cannot_supply_real_data(self):
        self.login()
        self.assertEqual(self.client.post('/api/demo/cases', json={'applicant': 'other'}).status_code, 400)
        with patch.object(db, 'DEMO_CASE_LIMIT', 3):
            self.assertEqual(self.client.post('/api/demo/cases', json={}).status_code, 429)


if __name__ == '__main__':
    unittest.main()
