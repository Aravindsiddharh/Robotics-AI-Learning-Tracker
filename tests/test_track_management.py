
import copy
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.tracks import (
    add_track,
    get_track,
    list_tracks,
    load_config,
    save_config,
    set_track_status,
    update_track,
    TrackValidationError
)


class TrackManagementTests(unittest.TestCase):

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
                    "id": "dl",
                    "name": "Deep Learning",
                    "status": "blocked",
                    "minutes": 60,
                    "prerequisite": "ml"
                }
            ]
        }

        self.new_track = {
            "id": "rl",
            "name": "Reinforcement Learning",
            "status": "backlog",
            "minutes": 45,
            "keywords": [
                "reinforcement learning",
                "q-learning"
            ]
        }

    def test_list_all_tracks(self):

        tracks = list_tracks(self.config)

        self.assertEqual(len(tracks), 2)

    def test_list_tracks_by_status(self):

        tracks = list_tracks(
            self.config,
            "active"
        )

        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0]["id"], "ml")

    def test_invalid_status_filter(self):

        with self.assertRaises(TrackValidationError):

            list_tracks(
                self.config,
                "unknown"
            )

    def test_list_returns_independent_copy(self):

        tracks = list_tracks(self.config)

        tracks[0]["minutes"] = 999

        self.assertEqual(
            self.config["tracks"][0]["minutes"],
            60
        )

    def test_get_track(self):

        track = get_track(
            self.config,
            "ml"
        )

        self.assertEqual(
            track["name"],
            "Machine Learning"
        )

    def test_get_unknown_track(self):

        with self.assertRaises(TrackValidationError):

            get_track(
                self.config,
                "unknown"
            )

    def test_get_returns_independent_copy(self):

        track = get_track(self.config, "ml")

        track["minutes"] = 999

        self.assertEqual(
            self.config["tracks"][0]["minutes"],
            60
        )

    def test_add_track(self):

        updated = add_track(
            self.config,
            self.new_track
        )

        self.assertEqual(
            len(updated["tracks"]),
            3
        )

        self.assertEqual(
            get_track(updated, "rl")["minutes"],
            45
        )

        self.assertEqual(
            len(self.config["tracks"]),
            2
        )

    def test_add_duplicate_track(self):

        with self.assertRaises(TrackValidationError):

            add_track(
                self.config,
                self.config["tracks"][0]
            )

    def test_add_track_is_independent(self):

        updated = add_track(
            self.config,
            self.new_track
        )

        self.new_track["keywords"].append("new keyword")

        self.assertNotIn(
            "new keyword",
            get_track(updated, "rl")["keywords"]
        )

    def test_update_track(self):

        updated = update_track(
            self.config,
            "ml",
            {
                "name": "Applied Machine Learning",
                "minutes": 90
            }
        )

        track = get_track(updated, "ml")

        self.assertEqual(
            track["name"],
            "Applied Machine Learning"
        )

        self.assertEqual(track["minutes"], 90)

        self.assertEqual(
            get_track(self.config, "ml")["minutes"],
            60
        )

    def test_track_id_is_immutable(self):

        with self.assertRaises(TrackValidationError):

            update_track(
                self.config,
                "ml",
                {"id": "new-ml"}
            )

    def test_update_unknown_track(self):

        with self.assertRaises(TrackValidationError):

            update_track(
                self.config,
                "unknown",
                {"minutes": 90}
            )

    def test_unsupported_field(self):

        with self.assertRaises(TrackValidationError):

            update_track(
                self.config,
                "ml",
                {"unsupported": True}
            )

    def test_remove_optional_field(self):

        updated = update_track(
            self.config,
            "dl",
            {"prerequisite": None}
        )

        self.assertNotIn(
            "prerequisite",
            get_track(updated, "dl")
        )

        self.assertIn(
            "prerequisite",
            get_track(self.config, "dl")
        )

    def test_invalid_update_preserves_original(self):

        original = copy.deepcopy(self.config)

        with self.assertRaises(TrackValidationError):

            update_track(
                self.config,
                "ml",
                {"minutes": -60}
            )

        self.assertEqual(
            self.config,
            original
        )

    def test_update_rejects_circular_dependency(self):

        with self.assertRaises(TrackValidationError):

            update_track(
                self.config,
                "ml",
                {"prerequisite": "dl"}
            )

    def test_pause_and_resume(self):

        paused = set_track_status(
            self.config,
            "ml",
            "paused"
        )

        self.assertEqual(
            get_track(paused, "ml")["status"],
            "paused"
        )

        resumed = set_track_status(
            paused,
            "ml",
            "active"
        )

        self.assertEqual(
            get_track(resumed, "ml")["status"],
            "active"
        )

    def test_archive_preserves_track(self):

        updated = set_track_status(
            self.config,
            "ml",
            "archived"
        )

        track = get_track(updated, "ml")

        self.assertEqual(
            track["status"],
            "archived"
        )

        self.assertEqual(
            track["minutes"],
            60
        )

        self.assertEqual(
            len(updated["tracks"]),
            2
        )

    def test_invalid_status_change(self):

        with self.assertRaises(TrackValidationError):

            set_track_status(
                self.config,
                "ml",
                "invalid"
            )

    def test_save_and_reload(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "learning.json"

            saved = save_config(
                self.config,
                path
            )

            self.assertEqual(saved, path)

            self.assertEqual(
                load_config(path),
                self.config
            )

    def test_save_replaces_existing_configuration(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "learning.json"

            save_config(self.config, path)

            updated = add_track(
                self.config,
                self.new_track
            )

            save_config(updated, path)

            self.assertEqual(
                load_config(path),
                updated
            )

            self.assertEqual(
                len(list(Path(directory).iterdir())),
                1
            )

    def test_invalid_save_preserves_existing_file(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "learning.json"

            save_config(self.config, path)

            original = path.read_bytes()

            invalid = copy.deepcopy(self.config)

            invalid["tracks"][0]["minutes"] = -1

            with self.assertRaises(TrackValidationError):

                save_config(invalid, path)

            self.assertEqual(
                path.read_bytes(),
                original
            )

    def test_failed_replacement_preserves_original(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "learning.json"

            save_config(self.config, path)

            original = path.read_bytes()

            updated = add_track(
                self.config,
                self.new_track
            )

            with patch(
                "scripts.tracks.os.replace",
                side_effect=OSError("Simulated write failure")
            ):

                with self.assertRaises(OSError):

                    save_config(updated, path)

            self.assertEqual(
                path.read_bytes(),
                original
            )

            self.assertEqual(
                len(list(Path(directory).iterdir())),
                1
            )


if __name__ == "__main__":
    unittest.main()
