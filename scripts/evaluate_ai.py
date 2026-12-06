"""Run small synthetic model probes; output requires human assessment.

Run from the project root: uv run python -m scripts.evaluate_ai --live
This invokes the configured model and can incur API charges. Results contain
only fictional fixture data and are stored under the ignored tmp directory.
"""

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from app.ai import assist

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests/fixtures/ai_eval_cases.json"
OUTPUT = ROOT / "tmp/ai-evaluation/latest.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="make real model requests (may incur charges)",
    )
    args = parser.parse_args()
    if not args.live:
        parser.error("pass --live to explicitly allow model requests")
    # Project-specific keys from .env take precedence over unrelated inherited
    # integration settings. Neither values nor headers are written to output.
    load_dotenv(ROOT / ".env", override=True)
    key = os.getenv("MUTATION_OPENAI_API_KEY", "").strip()
    if not key or key == "YOUR_OPENAI_API_KEY_HERE":
        parser.error("a configured project OpenAI key is required")
    model = os.getenv("MUTATION_OPENAI_MODEL", "gpt-6-luna").strip()
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    results = []
    for case in cases:
        start = time.monotonic()
        result = assist(case["case"], case["stage"])
        elapsed = round(time.monotonic() - start, 2)
        output = result["text"]
        # Mere substring presence is a navigation aid, not a safety/quality pass:
        # a response may contain a word while negating or misusing its meaning.
        indicators = {
            name: any(term in output for term in terms)
            for name, terms in case["checks"].items()
        }
        results.append(
            {
                "id": case["id"],
                "stage": case["stage"],
                "seconds": elapsed,
                "available": result["available"],
                "output": output,
                "message": result["message"],
                "heuristic_indicators": indicators,
                "manual_review": case["manual_review"],
            }
        )
        print(
            f"{case['id']}: available={result['available']}, seconds={elapsed}; human review required"
        )
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "note": "Substring indicators are heuristics, not correctness or safety verdicts. Review each output manually.",
        "results": results,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Synthetic results saved to {OUTPUT}")
    return 0 if all(item["available"] for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
