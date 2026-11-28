
import datetime as dt
import sys
import unittest

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "scripts"))

from commits import (
    local_date,
    parse_commit,
    deduplicate_commits,
    calculate_statistics
)


class CommitTests(unittest.TestCase):

    def setUp(self):

        self.commit = {
            "sha": "abc123",
            "html_url": "https://github.com/example/repo/commit/abc123",
            "commit": {
                "author": {
                    "date": "2026-12-01T20:00:00Z"
                },
                "message": "Update navigation controller\nDetails"
            }
        }

        self.record = parse_commit(
            self.commit,
            "Multi-kind-Robot-system",
            "main",
            "fleet",
            "Asia/Kolkata"
        )

    def test_timezone_conversion(self):

        result = local_date(
            "2026-12-01T20:00:00Z",
            "Asia/Kolkata"
        )

        self.assertEqual(result, "2026-12-02")

    def test_parse_commit(self):

        self.assertEqual(self.record["sha"], "abc123")

        self.assertEqual(
            self.record["message"],
            "Update navigation controller"
        )

        self.assertEqual(self.record["track"], "fleet")

    def test_duplicate_branches(self):

        second = {
            **self.record,
            "branches": ["humble"]
        }

        result = deduplicate_commits(
            [self.record, second]
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["branches"],
            ["humble", "main"]
        )

    def test_different_repositories(self):

        second = {
            **self.record,
            "repository": "Another-repository"
        }

        result = deduplicate_commits(
            [self.record, second]
        )

        self.assertEqual(len(result), 2)

    def test_statistics(self):

        result = calculate_statistics(
            [self.record],
            dt.date(2026, 12, 2)
        )

        self.assertEqual(result["total_commits"], 1)
        self.assertEqual(result["active_development_days"], 1)
        self.assertEqual(result["commits_today"], 1)
        self.assertEqual(result["commits_this_week"], 1)
        self.assertEqual(result["commits_this_month"], 1)
        self.assertEqual(result["by_track"]["fleet"], 1)

    def test_empty_statistics(self):

        result = calculate_statistics(
            [],
            dt.date(2026, 12, 1)
        )

        self.assertEqual(result["total_commits"], 0)
        self.assertEqual(result["active_repositories"], 0)

    def test_previous_month_statistics(self):

        result = calculate_statistics(
            [self.record],
            dt.date(2027, 1, 5)
        )

        self.assertEqual(result["total_commits"], 1)
        self.assertEqual(result["commits_this_month"], 0)
        self.assertEqual(result["by_month"]["2026-12"], 1)


if __name__ == "__main__":
    unittest.main()
