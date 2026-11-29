
import contextlib
import io
import json
import tempfile
import unittest

from pathlib import Path

from scripts.tracks import (
    main,
    load_config,
    save_config
)


class TrackCLITests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.path = (
            Path(self.directory.name)
            / "learning.json"
        )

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

        save_config(
            self.config,
            self.path
        )

    def run_cli(self, *arguments):

        stdout = io.StringIO()
        stderr = io.StringIO()

        with (
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr)
        ):

            try:

                code = main([
                    "--config",
                    str(self.path),
                    *arguments
                ])

            except SystemExit as exc:

                code = exc.code

        return (
            code,
            stdout.getvalue(),
            stderr.getvalue()
        )

    def test_help(self):

        code, output, _ = self.run_cli("--help")

        self.assertEqual(code, 0)
        self.assertIn("Manage", output)

    def test_validate(self):

        code, output, _ = self.run_cli("validate")

        self.assertEqual(code, 0)
        self.assertIn("PASSED", output)

    def test_list_tracks(self):

        code, output, _ = self.run_cli("list")

        self.assertEqual(code, 0)
        self.assertIn("Machine Learning", output)
        self.assertIn("Deep Learning", output)
        self.assertIn("Total tracks: 2", output)

    def test_list_by_status(self):

        code, output, _ = self.run_cli(
            "list",
            "--status",
            "active"
        )

        self.assertEqual(code, 0)
        self.assertIn("Machine Learning", output)
        self.assertNotIn("Deep Learning", output)

    def test_show_track(self):

        code, output, _ = self.run_cli(
            "show",
            "ml"
        )

        self.assertEqual(code, 0)

        track = json.loads(output)

        self.assertEqual(track["id"], "ml")
        self.assertEqual(track["minutes"], 60)

    def test_show_unknown_track(self):

        code, _, error = self.run_cli(
            "show",
            "unknown"
        )

        self.assertEqual(code, 1)
        self.assertIn("Track not found", error)

    def test_pause_preview(self):

        code, output, _ = self.run_cli(
            "pause",
            "ml"
        )

        self.assertEqual(code, 0)
        self.assertIn("PREVIEW MODE", output)
        self.assertIn('"paused"', output)

        self.assertEqual(
            load_config(self.path),
            self.config
        )

    def test_pause_apply(self):

        code, output, _ = self.run_cli(
            "pause",
            "ml",
            "--apply"
        )

        self.assertEqual(code, 0)
        self.assertIn("Changes saved", output)

        config = load_config(self.path)

        self.assertEqual(
            config["tracks"][0]["status"],
            "paused"
        )

    def test_resume_apply(self):

        self.run_cli(
            "pause",
            "ml",
            "--apply"
        )

        code, _, _ = self.run_cli(
            "resume",
            "ml",
            "--apply"
        )

        self.assertEqual(code, 0)

        self.assertEqual(
            load_config(self.path)["tracks"][0]["status"],
            "active"
        )

    def test_activate_apply(self):

        code, _, _ = self.run_cli(
            "activate",
            "dl",
            "--apply"
        )

        self.assertEqual(code, 0)

        self.assertEqual(
            load_config(self.path)["tracks"][1]["status"],
            "active"
        )

    def test_complete_apply(self):

        code, _, _ = self.run_cli(
            "complete",
            "ml",
            "--apply"
        )

        self.assertEqual(code, 0)

        self.assertEqual(
            load_config(self.path)["tracks"][0]["status"],
            "completed"
        )

    def test_archive_apply(self):

        code, _, _ = self.run_cli(
            "archive",
            "ml",
            "--apply"
        )

        self.assertEqual(code, 0)

        config = load_config(self.path)

        self.assertEqual(len(config["tracks"]), 2)

        self.assertEqual(
            config["tracks"][0]["status"],
            "archived"
        )

    def test_add_preview(self):

        track = {
            "id": "rl",
            "name": "Reinforcement Learning",
            "status": "backlog",
            "minutes": 45
        }

        code, output, _ = self.run_cli(
            "add",
            "--data",
            json.dumps(track)
        )

        self.assertEqual(code, 0)
        self.assertIn("PREVIEW MODE", output)

        self.assertEqual(
            load_config(self.path),
            self.config
        )

    def test_add_apply(self):

        track = {
            "id": "rl",
            "name": "Reinforcement Learning",
            "status": "backlog",
            "minutes": 45
        }

        code, _, _ = self.run_cli(
            "add",
            "--data",
            json.dumps(track),
            "--apply"
        )

        self.assertEqual(code, 0)

        self.assertEqual(
            len(load_config(self.path)["tracks"]),
            3
        )

    def test_edit_preview(self):

        code, output, _ = self.run_cli(
            "edit",
            "ml",
            "--data",
            '{"minutes":90}'
        )

        self.assertEqual(code, 0)
        self.assertIn("PREVIEW MODE", output)

        self.assertEqual(
            load_config(self.path),
            self.config
        )

    def test_edit_apply(self):

        code, _, _ = self.run_cli(
            "edit",
            "ml",
            "--data",
            '{"minutes":90}',
            "--apply"
        )

        self.assertEqual(code, 0)

        self.assertEqual(
            load_config(self.path)["tracks"][0]["minutes"],
            90
        )

    def test_invalid_edit_preserves_file(self):

        original = self.path.read_bytes()

        code, _, error = self.run_cli(
            "edit",
            "ml",
            "--data",
            '{"minutes":-1}',
            "--apply"
        )

        self.assertEqual(code, 1)
        self.assertIn("positive integer", error)

        self.assertEqual(
            self.path.read_bytes(),
            original
        )

    def test_invalid_json(self):

        code, _, error = self.run_cli(
            "edit",
            "ml",
            "--data",
            "{invalid}"
        )

        self.assertEqual(code, 2)
        self.assertIn("Invalid JSON", error)

    def test_json_must_be_object(self):

        code, _, error = self.run_cli(
            "edit",
            "ml",
            "--data",
            "[1,2,3]"
        )

        self.assertEqual(code, 2)
        self.assertIn("Expected a JSON object", error)

    def test_no_changes_required(self):

        original = self.path.read_bytes()

        code, output, _ = self.run_cli(
            "activate",
            "ml",
            "--apply"
        )

        self.assertEqual(code, 0)
        self.assertIn("No changes required", output)

        self.assertEqual(
            self.path.read_bytes(),
            original
        )

    def test_invalid_status_filter(self):

        code, _, error = self.run_cli(
            "list",
            "--status",
            "invalid"
        )

        self.assertEqual(code, 2)
        self.assertIn("invalid choice", error)

    def test_missing_configuration(self):

        self.path.unlink()

        code, _, error = self.run_cli("validate")

        self.assertEqual(code, 1)
        self.assertIn("Error:", error)


if __name__ == "__main__":
    unittest.main()
