
import datetime as dt
import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "scripts"))

from analytics import (
    percentage,
    calculate_consistency,
    calculate_time_analytics,
    classify_task,
    calculate_track_analytics,
    calculate_backlog,
    calculate_daily_activity,
    build_analytics
)

from progress import parse_issue


class AnalyticsTests(unittest.TestCase):

    def setUp(self):

        self.record = {
            "issue_number": 100,
            "date": "2026-12-01",
            "state": "open",
            "completed_tasks": 1,
            "pending_tasks": 1,
            "total_tasks": 2,
            "completion_percentage": 50.0,
            "planned_minutes": 150,
            "actual_minutes": 120,
            "tasks": [
                {
                    "description": "Multi-robot fleet — 90 min",
                    "completed": True,
                    "planned_minutes": 90
                },
                {
                    "description": "Machine Learning — 60 min",
                    "completed": False,
                    "planned_minutes": 60
                }
            ]
        }

        self.commit = {
            "sha": "abc123",
            "repository": "Multi-kind-Robot-system",
            "branches": ["main"],
            "track": "fleet",
            "date": "2026-12-01",
            "timestamp": "2026-12-01T08:00:00Z"
        }

    def test_percentage(self):

        self.assertEqual(
            percentage(3, 4),
            75.0
        )

        self.assertIsNone(
            percentage(0, 0)
        )

    def test_consistency(self):

        result = calculate_consistency(
            [self.record]
        )

        self.assertEqual(
            result["active_scheduled_days"], 1
        )

        self.assertEqual(
            result["current_streak"], 1
        )

        self.assertEqual(
            result["consistency_percentage"], 100.0
        )

    def test_time_analytics(self):

        result = calculate_time_analytics(
            [self.record]
        )

        self.assertEqual(
            result["planned_hours"], 2.5
        )

        self.assertEqual(
            result["actual_hours"], 2.0
        )

        self.assertEqual(
            result["schedule_adherence_percentage"],
            80.0
        )

    def test_missing_hours(self):

        record = {
            **self.record,
            "actual_minutes": None
        }

        result = calculate_time_analytics(
            [record]
        )

        self.assertEqual(
            result["scheduled_days_missing_hours"], 1
        )

        self.assertIsNone(
            result["schedule_adherence_percentage"]
        )

    def test_task_classification(self):

        self.assertEqual(
            classify_task("Mathematics for ML"),
            "math"
        )

        self.assertEqual(
            classify_task("Isaac Sim Self-Driving Car"),
            "isaac"
        )

        self.assertEqual(
            classify_task("Deep Learning"),
            "dl"
        )

    def test_track_analytics(self):

        result = calculate_track_analytics(
            [self.record]
        )

        self.assertEqual(
            result["fleet"]["completion_percentage"],
            100.0
        )

        self.assertEqual(
            result["ml"]["completion_percentage"],
            0.0
        )

    def test_backlog(self):

        result = calculate_backlog(
            [self.record]
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["track"], "ml"
        )

    def test_daily_activity(self):

        result = calculate_daily_activity(
            [self.record],
            [self.commit]
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["commits"], 1
        )

        self.assertEqual(
            result[0]["completed_tasks"], 1
        )

    def test_empty_analytics(self):

        result = build_analytics(
            [],
            [],
            dt.date(2026, 12, 1)
        )

        self.assertEqual(
            result["learning"]["total_tasks"], 0
        )

        self.assertEqual(
            result["technical_development"]["total_commits"],
            0
        )

    def test_unified_analytics(self):

        result = build_analytics(
            [self.record],
            [self.commit],
            dt.date(2026, 12, 1)
        )

        self.assertEqual(
            result["learning"]["completion_percentage"],
            50.0
        )

        self.assertEqual(
            result["technical_development"]["total_commits"],
            1
        )

        self.assertEqual(
            result["consistency"]["longest_streak"],
            1
        )

    def test_progress_task_details(self):

        issue = {
            "number": 101,
            "title": "Daily Learning — 2026-12-01",
            "state": "open",
            "body": (
                "## Targets\n"
                "- [x] Multi-robot fleet — 90 min\n"
                "- [ ] Machine Learning — 60 min\n"
                "Planned study: 150 minutes.\n"
                "## Daily report\n"
                "- Actual study minutes: 120\n"
            )
        }

        result = parse_issue(issue)

        self.assertEqual(len(result["tasks"]), 2)

        self.assertTrue(
            result["tasks"][0]["completed"]
        )

        self.assertFalse(
            result["tasks"][1]["completed"]
        )

        self.assertEqual(
            result["tasks"][0]["planned_minutes"], 90
        )


if __name__ == "__main__":

    unittest.main()
