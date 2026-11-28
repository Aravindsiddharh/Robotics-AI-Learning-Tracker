
import datetime as dt
import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "scripts"))

from reports import (
    previous_week,
    previous_month,
    filter_records,
    format_duration,
    generate_report,
    report_path
)


class ReportTests(unittest.TestCase):

    def setUp(self):

        self.records = [

            {
                "issue_number": 100,
                "date": "2026-12-01",
                "state": "closed",
                "completed_tasks": 5,
                "pending_tasks": 1,
                "total_tasks": 6,
                "completion_percentage": 83.33,
                "planned_minutes": 480,
                "actual_minutes": 420
            },

            {
                "issue_number": 101,
                "date": "2026-12-02",
                "state": "closed",
                "completed_tasks": 6,
                "pending_tasks": 0,
                "total_tasks": 6,
                "completion_percentage": 100,
                "planned_minutes": 480,
                "actual_minutes": 450
            },

            {
                "issue_number": 102,
                "date": "2027-01-01",
                "state": "open",
                "completed_tasks": 0,
                "pending_tasks": 5,
                "total_tasks": 5,
                "completion_percentage": 0,
                "planned_minutes": 240,
                "actual_minutes": None
            }

        ]


    def test_previous_week(self):

        start, end = previous_week(
            dt.date(2026, 12, 7)
        )

        self.assertEqual(
            start,
            dt.date(2026, 11, 30)
        )

        self.assertEqual(
            end,
            dt.date(2026, 12, 6)
        )


    def test_previous_month_year_boundary(self):

        start, end = previous_month(
            dt.date(2027, 1, 1)
        )

        self.assertEqual(
            start,
            dt.date(2026, 12, 1)
        )

        self.assertEqual(
            end,
            dt.date(2026, 12, 31)
        )


    def test_filter_records(self):

        records = filter_records(

            self.records,

            dt.date(2026, 12, 1),

            dt.date(2026, 12, 31)

        )

        self.assertEqual(len(records), 2)


    def test_format_duration(self):

        self.assertEqual(
            format_duration(90),
            "1h 30m"
        )

        self.assertEqual(
            format_duration(None),
            "Not reported"
        )


    def test_generate_report(self):

        report = generate_report(

            self.records,

            dt.date(2026, 12, 1),

            dt.date(2026, 12, 31),

            "monthly"

        )

        self.assertIn(
            "# Monthly Learning Report",
            report
        )

        self.assertIn(
            "| Completed tasks | 11 |",
            report
        )

        self.assertIn(
            "| Planned study hours | 16.0 |",
            report
        )

        self.assertIn(
            "| Reported study hours | 14.5 |",
            report
        )

        self.assertIn(
            "| Task completion | 91.67% |",
            report
        )


    def test_report_path(self):

        path = report_path(
            "weekly",
            dt.date(2026, 11, 30)
        )

        self.assertEqual(
            path.name,
            "2026-W49.md"
        )

        path = report_path(
            "monthly",
            dt.date(2026, 12, 1)
        )

        self.assertEqual(
            path.name,
            "2026-12.md"
        )


if __name__ == "__main__":

    unittest.main()
