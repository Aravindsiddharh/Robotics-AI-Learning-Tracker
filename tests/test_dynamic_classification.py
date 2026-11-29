
import copy
import datetime as dt
import unittest

from scripts.analytics import (
    classify_task,
    classify_legacy_task,
    calculate_track_analytics,
    calculate_backlog,
    build_analytics
)

from scripts.tracks import (
    add_track,
    update_track,
    set_track_status
)


class DynamicClassificationTests(unittest.TestCase):

    def setUp(self):

        self.config = {
            "start_date": "2026-12-01",
            "timezone": "Asia/Kolkata",
            "tracks": [
                {
                    "id": "ml",
                    "name": "Machine Learning",
                    "status": "active",
                    "minutes": 60,
                    "keywords": [
                        "machine learning",
                        "regression"
                    ]
                },
                {
                    "id": "robotics",
                    "name": "Robotics — Coursera",
                    "status": "active",
                    "minutes": 45,
                    "keywords": ["robotics"]
                },
                {
                    "id": "vision",
                    "name": "Vision-based robotics projects",
                    "status": "backlog",
                    "minutes": 60,
                    "keywords": [
                        "computer vision",
                        "vision"
                    ]
                },
                {
                    "id": "cv",
                    "name": "OpenCV and Computer Vision",
                    "status": "backlog",
                    "minutes": 60,
                    "keywords": ["opencv"]
                },
                {
                    "id": "isaac",
                    "name": "Isaac Sim Self-Driving Car",
                    "status": "active",
                    "minutes": 240,
                    "keywords": ["isaac"]
                },
                {
                    "id": "sdc",
                    "name": "Self-Driving Cars Specialization",
                    "status": "backlog",
                    "minutes": 60,
                    "keywords": ["self-driving"]
                },
                {
                    "id": "dl",
                    "name": "Deep Learning",
                    "status": "blocked",
                    "minutes": 60,
                    "prerequisite": "ml",
                    "keywords": ["deep learning"]
                }
            ]
        }

        self.record = {
            "issue_number": 100,
            "date": "2026-12-01",
            "state": "open",
            "completed_tasks": 1,
            "pending_tasks": 1,
            "total_tasks": 2,
            "completion_percentage": 50.0,
            "planned_minutes": 105,
            "actual_minutes": 90,
            "tasks": [
                {
                    "description": "Machine Learning — 60 min",
                    "completed": True,
                    "planned_minutes": 60,
                    "track_id": "ml"
                },
                {
                    "description": "Applied AI — 45 min",
                    "completed": False,
                    "planned_minutes": 45,
                    "track_id": "ml"
                }
            ]
        }

    def classify(self, description, track_id=None):

        return classify_task(
            description,
            config=self.config,
            track_id=track_id
        )

    def test_explicit_identifier(self):

        self.assertEqual(
            self.classify("Applied AI", "ml"),
            "ml"
        )

    def test_identifier_overrides_description(self):

        self.assertEqual(
            self.classify("Deep Learning", "ml"),
            "ml"
        )

    def test_identifier_without_configuration(self):

        self.assertEqual(
            classify_task(
                "Renamed activity",
                track_id="ml"
            ),
            "ml"
        )

    def test_unknown_explicit_identifier_preserved(self):

        self.assertEqual(
            self.classify(
                "Historical learning activity",
                "old-track"
            ),
            "old-track"
        )

    def test_configured_exact_name(self):

        self.assertEqual(
            self.classify("Machine Learning"),
            "ml"
        )

    def test_configured_name_with_duration(self):

        self.assertEqual(
            self.classify(
                "Machine Learning — 60 min"
            ),
            "ml"
        )

    def test_configured_name_with_fixed_time(self):

        self.assertEqual(
            self.classify(
                "Isaac Sim Self-Driving Car "
                "(14:30–18:30 IST) — 240 min"
            ),
            "isaac"
        )

    def test_vision_name_overrides_robotics_keyword(self):

        self.assertEqual(
            self.classify(
                "Vision-based robotics projects"
            ),
            "vision"
        )

    def test_opencv_name_overrides_vision_keyword(self):

        self.assertEqual(
            self.classify(
                "OpenCV and Computer Vision"
            ),
            "cv"
        )

    def test_configured_keyword(self):

        self.assertEqual(
            self.classify(
                "Linear regression practice"
            ),
            "ml"
        )

    def test_case_insensitive_matching(self):

        self.assertEqual(
            self.classify(
                "MACHINE LEARNING"
            ),
            "ml"
        )

    def test_longest_keyword_preferred(self):

        self.assertEqual(
            self.classify(
                "Computer vision and robotics practice"
            ),
            "vision"
        )

    def test_longest_name_preferred(self):

        config = add_track(
            self.config,
            {
                "id": "advanced-ml",
                "name": "Machine Learning — Advanced",
                "status": "active",
                "minutes": 60
            }
        )

        self.assertEqual(
            classify_task(
                "Machine Learning — Advanced — 60 min",
                config=config
            ),
            "advanced-ml"
        )

    def test_keyword_tie_breaker(self):

        config = copy.deepcopy(self.config)

        config = add_track(
            config,
            {
                "id": "z-track",
                "name": "First activity",
                "status": "active",
                "minutes": 30,
                "keywords": ["shared keyword"]
            }
        )

        config = add_track(
            config,
            {
                "id": "a-track",
                "name": "Second activity",
                "status": "active",
                "minutes": 30,
                "keywords": ["shared keyword"]
            }
        )

        self.assertEqual(
            classify_task(
                "Practice shared keyword",
                config=config
            ),
            "a-track"
        )

    def test_dynamic_track_name(self):

        config = add_track(
            self.config,
            {
                "id": "rl",
                "name": "Reinforcement Learning",
                "status": "active",
                "minutes": 45,
                "keywords": ["q-learning"]
            }
        )

        self.assertEqual(
            classify_task(
                "Reinforcement Learning",
                config=config
            ),
            "rl"
        )

    def test_dynamic_track_keyword(self):

        config = add_track(
            self.config,
            {
                "id": "rl",
                "name": "Reinforcement Learning",
                "status": "active",
                "minutes": 45,
                "keywords": ["q-learning"]
            }
        )

        self.assertEqual(
            classify_task(
                "Q-learning practice",
                config=config
            ),
            "rl"
        )

    def test_legacy_fallback(self):

        self.assertEqual(
            self.classify(
                "Mathematics for ML"
            ),
            "math"
        )

    def test_legacy_classifier_preserved(self):

        self.assertEqual(
            classify_legacy_task(
                "Multi-robot fleet"
            ),
            "fleet"
        )

    def test_unknown_description(self):

        self.assertEqual(
            self.classify(
                "Unrecognized activity"
            ),
            "other"
        )

    def test_sunday_rest_classification(self):

        self.assertEqual(
            self.classify(
                "Rest / optional revision and catch-up"
            ),
            "rest"
        )

    def test_weekly_review_classification(self):

        self.assertEqual(
            self.classify(
                "Weekly review: progress"
            ),
            "review"
        )

    def test_classification_does_not_modify_config(self):

        original = copy.deepcopy(
            self.config
        )

        self.classify("Machine Learning")

        self.assertEqual(
            self.config,
            original
        )

    def test_historical_progress_after_rename(self):

        renamed = update_track(
            self.config,
            "ml",
            {"name": "Applied AI"}
        )

        original = calculate_track_analytics(
            [self.record],
            config=self.config
        )

        updated = calculate_track_analytics(
            [self.record],
            config=renamed
        )

        self.assertEqual(
            original,
            updated
        )

    def test_historical_progress_after_archive(self):

        archived = set_track_status(
            self.config,
            "ml",
            "archived"
        )

        result = calculate_track_analytics(
            [self.record],
            config=archived
        )

        self.assertEqual(
            result["ml"]["total_tasks"],
            2
        )

        self.assertEqual(
            result["ml"]["planned_minutes"],
            105
        )

        self.assertEqual(
            result["ml"]["completion_percentage"],
            50.0
        )

    def test_historical_progress_after_pause(self):

        paused = set_track_status(
            self.config,
            "ml",
            "paused"
        )

        result = calculate_track_analytics(
            [self.record],
            config=paused
        )

        self.assertEqual(
            result["ml"]["completed_tasks"],
            1
        )

    def test_backlog_uses_permanent_identifier(self):

        result = calculate_backlog(
            [self.record],
            config=self.config
        )

        self.assertEqual(
            len(result),
            1
        )

        self.assertEqual(
            result[0]["track"],
            "ml"
        )

        self.assertEqual(
            result[0]["description"],
            "Applied AI — 45 min"
        )

    def test_rest_excluded_from_backlog(self):

        record = copy.deepcopy(
            self.record
        )

        record["tasks"].append({
            "description": (
                "Rest / optional revision and catch-up"
            ),
            "completed": False,
            "planned_minutes": None,
            "track_id": None
        })

        result = calculate_backlog(
            [record],
            config=self.config
        )

        self.assertEqual(
            len(result),
            1
        )

    def test_unified_analytics_uses_identifiers(self):

        result = build_analytics(
            [self.record],
            [],
            dt.date(2026, 12, 1),
            config=self.config
        )

        self.assertEqual(
            result["learning_tracks"]["ml"][
                "total_tasks"
            ],
            2
        )

        self.assertEqual(
            result["backlog"][0]["track"],
            "ml"
        )

    def test_unified_analytics_passes_configuration(self):

        record = copy.deepcopy(
            self.record
        )

        record["tasks"][1] = {
            "description": "Vision-based robotics projects",
            "completed": False,
            "planned_minutes": 45,
            "track_id": None
        }

        result = build_analytics(
            [record],
            [],
            dt.date(2026, 12, 1),
            config=self.config
        )

        self.assertEqual(
            result["learning_tracks"]["vision"][
                "total_tasks"
            ],
            1
        )

        self.assertEqual(
            result["backlog"][0]["track"],
            "vision"
        )

    def test_legacy_record_without_track_id(self):

        record = copy.deepcopy(
            self.record
        )

        record["tasks"] = [{
            "description": "Machine Learning — 60 min",
            "completed": True,
            "planned_minutes": 60
        }]

        result = calculate_track_analytics(
            [record],
            config=self.config
        )

        self.assertEqual(
            result["ml"]["total_tasks"],
            1
        )


if __name__ == "__main__":

    unittest.main()
