
import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "scripts"))

from progress import parse_issue, calculate_progress


class ProgressTests(unittest.TestCase):

    def setUp(self):

        self.issue = {
            "number": 100,
            "title": "Daily Learning — 2026-12-01",
            "state": "open",
            "body": """
## Targets

- [x] Multi-robot fleet — 90 min
- [x] Machine Learning — 60 min
- [ ] Robotics Coursera — 45 min
- [ ] Mathematics for ML — 30 min

Planned study: 225 minutes.

## Daily report

- Actual study minutes: 150
- Concepts learned: Linear regression
- Practical results / commit links:
- Blockers:
- Next targets:
"""
        }

    def test_parse_issue(self):

        result = parse_issue(self.issue)

        self.assertEqual(result["completed_tasks"], 2)
        self.assertEqual(result["pending_tasks"], 2)
        self.assertEqual(result["total_tasks"], 4)
        self.assertEqual(result["planned_minutes"], 225)
        self.assertEqual(result["actual_minutes"], 150)
        self.assertEqual(result["completion_percentage"], 50.0)

    def test_calculate_progress(self):

        record = parse_issue(self.issue)

        result = calculate_progress([record])

        self.assertEqual(result["learning_days"], 1)
        self.assertEqual(result["completed_tasks"], 2)
        self.assertEqual(result["pending_tasks"], 2)
        self.assertEqual(result["completion_percentage"], 50.0)
        self.assertEqual(result["planned_study_hours"], 3.75)
        self.assertEqual(result["actual_study_hours"], 2.5)
        self.assertEqual(result["open_issues"], 1)

    def test_empty_progress(self):

        result = calculate_progress([])

        self.assertEqual(result["learning_days"], 0)
        self.assertEqual(result["total_tasks"], 0)
        self.assertEqual(result["completion_percentage"], 0)

    def test_missing_actual_minutes(self):

        self.issue["body"] = self.issue["body"].replace(
            "Actual study minutes: 150",
            "Actual study minutes:"
        )

        result = parse_issue(self.issue)

        self.assertIsNone(result["actual_minutes"])

    def test_completed_day(self):

        self.issue["body"] = self.issue["body"].replace(
            "- [ ]",
            "- [x]"
        )

        self.issue["state"] = "closed"

        record = parse_issue(self.issue)

        result = calculate_progress([record])

        self.assertEqual(result["fully_completed_days"], 1)
        self.assertEqual(result["completion_percentage"], 100.0)
        self.assertEqual(result["open_issues"], 0)


if __name__ == "__main__":
    unittest.main()
