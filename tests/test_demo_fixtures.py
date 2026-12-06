"""The fictional intake case gives the assistant a source mismatch to inspect."""

import io
import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from app import ai, db


class DemoFixtureTest(unittest.TestCase):
    def test_persisted_intake_case_and_fresh_copy_expose_both_sources_to_ai(self):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "अभिलेखों की जाँच करें।"}],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "cases.sqlite3")
            db.initialize(path)
            with closing(db.connect(path)) as conn:
                original = db.detail(conn, 1)
                copy = db.create_demo_case(conn, "परीक्षक")
            for detail in (original, copy):
                with self.subTest(reference=detail["case"]["reference"]):
                    case = detail["case"]
                    self.assertEqual(case["status"], "intake")
                    self.assertIn("काल्पनिक", detail["events"][0]["detail"])
                    documents = {doc["label"]: doc["text"] for doc in case["documents"]}
                    self.assertIn("142", documents["आवेदन"])
                    self.assertIn("143", documents["पंजीकृत विलेख"])
                    with (
                        patch.dict(
                            os.environ,
                            {"MUTATION_OPENAI_API_KEY": "test-key"},
                            clear=True,
                        ),
                        patch(
                            "urllib.request.OpenerDirector.open",
                            return_value=io.BytesIO(json.dumps(response).encode()),
                        ) as opened,
                    ):
                        ai.assist(case, "intake")
                        payload = json.loads(opened.call_args.args[0].data)
                        data = json.loads(
                            payload["input"][1]["content"].split("\n", 1)[1]
                        )
                        self.assertEqual(data["दस्तावेज़"], case["documents"])
