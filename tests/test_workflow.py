import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.workflow import validate_request, generate_offline_demo, WorkflowError


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.sample = json.loads(
            (ROOT / "examples" / "inputs" / "01_arad.json").read_text(encoding="utf-8")
        )

    def test_validate_sample(self):
        self.assertEqual(validate_request(self.sample)["child"]["age"], 7)

    def test_offline_output_contract(self):
        result = generate_offline_demo(self.sample)
        self.assertEqual(
            set(result.keys()),
            {"story_id", "title", "story", "moral", "age_range"}
        )
        self.assertIn("آراد", result["story"])
        self.assertEqual(result["age_range"], "6-8")

    def test_reject_invalid_age(self):
        bad = json.loads(json.dumps(self.sample))
        bad["child"]["age"] = 20
        with self.assertRaises(WorkflowError):
            validate_request(bad)


if __name__ == "__main__":
    unittest.main()
