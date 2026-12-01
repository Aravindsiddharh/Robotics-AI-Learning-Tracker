
import datetime as dt
import unittest

from scripts.daily import build
from scripts.progress import parse_issue

from scripts.tracks import (
    add_track,
    update_track
)


class TrackIdentifierTests(unittest.TestCase):

    def setUp(self):

        self.config = {
            "start_date": "2026-12-01",
            "timezone": "Asia/Kolkata",
            "tracks": [
                {
                    "id": "ml",
                    "name": "Machine Learning",
                    "status": "active",
                    "minutes": 60
                },
                {
                    "id": "isaac",
                    "name": "Isaac Sim",
                    "status": "active",
                    "minutes": 240,
                    "weekdays": [0, 1, 2, 3, 4],
                    "time": "14:30–18:30 IST"
                }
            ]
        }

        self.day = dt.date(2026, 12, 1)

    def make_issue(self, body, title=None):

        return {
            "number": 100,
            "title": title or "Daily Learning — 2026-12-01",
            "state": "open",
            "body": body
        }

    def test_generated_track_identifier(self):

        _, body = build(self.config, self.day)

        self.assertIn(
            "<!-- track:ml -->",
            body
        )

        self.assertIn(
            "<!-- track:isaac -->",
            body
        )

    def test_parse_track_identifier(self):

        issue = self.make_issue(
            "## Targets\n"
            "- [ ] Machine Learning — 60 min "
            "<!-- track:ml -->\n"
            "## Daily report\n"
        )

        result = parse_issue(issue)

        self.assertEqual(
            result["tasks"][0]["track_id"],
            "ml"
        )

    def test_metadata_removed_from_description(self):

        issue = self.make_issue(
            "- [ ] Machine Learning — 60 min "
            "<!-- track:ml -->"
        )

        result = parse_issue(issue)

        self.assertEqual(
            result["tasks"][0]["description"],
            "Machine Learning — 60 min"
        )

    def test_duration_preserved(self):

        issue = self.make_issue(
            "- [ ] Machine Learning — 60 min "
            "<!-- track:ml -->"
        )

        result = parse_issue(issue)

        self.assertEqual(
            result["tasks"][0]["planned_minutes"],
            60
        )

    def test_completion_preserved(self):

        issue = self.make_issue(
            "- [x] Machine Learning — 60 min "
            "<!-- track:ml -->"
        )

        result = parse_issue(issue)

        self.assertTrue(
            result["tasks"][0]["completed"]
        )

        self.assertEqual(
            result["completed_tasks"],
            1
        )

    def test_legacy_task_without_identifier(self):

        issue = self.make_issue(
            "- [ ] Machine Learning — 60 min"
        )

        result = parse_issue(issue)

        self.assertIsNone(
            result["tasks"][0]["track_id"]
        )

        self.assertEqual(
            result["tasks"][0]["planned_minutes"],
            60
        )

    def test_renamed_track_preserves_identifier(self):

        updated = update_track(
            self.config,
            "ml",
            {"name": "Applied ML"}
        )

        title, body = build(updated, self.day)

        result = parse_issue(
            self.make_issue(body, title)
        )

        task = result["tasks"][0]

        self.assertEqual(
            task["track_id"],
            "ml"
        )

        self.assertEqual(
            task["description"],
            "Applied ML — 60 min"
        )

    def test_dynamic_track_identifier(self):

        updated = add_track(
            self.config,
            {
                "id": "reinforcement-learning",
                "name": "Reinforcement Learning",
                "status": "active",
                "minutes": 45
            }
        )

        title, body = build(updated, self.day)

        result = parse_issue(
            self.make_issue(body, title)
        )

        self.assertIn(
            "reinforcement-learning",
            [
                task["track_id"]
                for task in result["tasks"]
            ]
        )

    def test_sunday_rest_without_identifier(self):

        title, body = build(
            self.config,
            dt.date(2026, 12, 6)
        )

        result = parse_issue(
            self.make_issue(body, title)
        )

        self.assertIsNone(
            result["tasks"][0]["track_id"]
        )

        self.assertEqual(
            result["planned_minutes"],
            0
        )

    def test_saturday_review_without_identifier(self):

        title, body = build(
            self.config,
            dt.date(2026, 12, 5)
        )

        result = parse_issue(
            self.make_issue(body, title)
        )

        review = result["tasks"][-1]

        self.assertIn(
            "Weekly review",
            review["description"]
        )

        self.assertIsNone(
            review["track_id"]
        )

    def test_end_to_end_generation_and_parsing(self):

        title, body = build(
            self.config,
            self.day
        )

        body = body.replace(
            "- [ ] Machine Learning",
            "- [x] Machine Learning"
        )

        result = parse_issue(
            self.make_issue(body, title)
        )

        self.assertEqual(
            result["total_tasks"],
            2
        )

        self.assertEqual(
            result["completed_tasks"],
            1
        )

        self.assertEqual(
            result["planned_minutes"],
            300
        )

        self.assertEqual(
            result["tasks"][0]["track_id"],
            "ml"
        )

        self.assertEqual(
            result["tasks"][1]["track_id"],
            "isaac"
        )

    def test_invalid_metadata_identifier(self):

        issue = self.make_issue(
            "- [ ] Machine Learning — 60 min "
            "<!-- track:INVALID ID -->"
        )

        result = parse_issue(issue)

        self.assertIsNone(
            result["tasks"][0]["track_id"]
        )


if __name__ == "__main__":
    unittest.main()
