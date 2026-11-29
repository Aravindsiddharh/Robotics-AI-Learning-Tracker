
"""Learning track configuration and validation."""

import argparse
import copy
import datetime as dt
import json
import os
import re
import stat
import sys
import tempfile

from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ROOT = Path(__file__).resolve().parents[1]

CONFIG_PATH = ROOT / "config" / "learning.json"

VALID_STATUSES = frozenset({
    "active",
    "blocked",
    "backlog",
    "completed",
    "paused",
    "archived"
})

TRACK_ID_PATTERN = re.compile(
    r"^[a-z][a-z0-9_-]*$"
)

RESERVED_TRACK_IDS = frozenset({
    "rest",
    "review",
    "other"
})
# ==========================================================
# Configuration errors
# ==========================================================

class TrackValidationError(ValueError):
    """Raised when learning configuration is invalid."""


# ==========================================================
# Date validation
# ==========================================================

def validate_date(value, field):

    if not isinstance(value, str):
        raise TrackValidationError(
            f"{field} must be a YYYY-MM-DD string"
        )

    try:

        result = dt.date.fromisoformat(value)

        if result.isoformat() != value:
            raise ValueError("Non-standard date")

        return result

    except ValueError as exc:

        raise TrackValidationError(
            f"{field} must be a valid YYYY-MM-DD date"
        ) from exc


# ==========================================================
# Individual track validation
# ==========================================================

def validate_track(track):

    if not isinstance(track, dict):
        raise TrackValidationError(
            "Each track must be an object"
        )

    required = (
        "id",
        "name",
        "status",
        "minutes"
    )

    for field in required:

        if field not in track:
            raise TrackValidationError(
                f"Missing required track field: {field}"
            )

    track_id = track["id"]

    if (
        not isinstance(track_id, str)
        or not TRACK_ID_PATTERN.fullmatch(track_id)
    ):
        raise TrackValidationError(
            f"Invalid track ID: {track_id}"
        )

    if track_id in RESERVED_TRACK_IDS:

        raise TrackValidationError(
            f"Reserved track ID: {track_id}"
        )

    name = track["name"]

    if (
        not isinstance(name, str)
        or not name.strip()
        or "\n" in name
        or "\r" in name
    ):
        raise TrackValidationError(
            f"{track_id}: name must be non-empty "
            "and single-line"
        )

    status = track["status"]

    if (
        not isinstance(status, str)
        or status not in VALID_STATUSES
    ):
        raise TrackValidationError(
            f"{track_id}: invalid status"
        )

    minutes = track["minutes"]

    if type(minutes) is not int or minutes <= 0:
        raise TrackValidationError(
            f"{track_id}: minutes must be a positive integer"
        )

    # Validate optional scheduling dates

    start = None
    end = None

    if "start" in track:

        start = validate_date(
            track["start"],
            f"{track_id}.start"
        )

    if "end" in track:

        end = validate_date(
            track["end"],
            f"{track_id}.end"
        )

    if start and end and start > end:
        raise TrackValidationError(
            f"{track_id}: start date is after end date"
        )

    # Validate permitted weekdays

    if "weekdays" in track:

        weekdays = track["weekdays"]

        if (
            not isinstance(weekdays, list)
            or not weekdays
            or any(
                type(day) is not int
                or not 0 <= day <= 6
                for day in weekdays
            )
        ):
            raise TrackValidationError(
                f"{track_id}: weekdays must contain "
                "integers from 0 to 6"
            )

        if len(weekdays) != len(set(weekdays)):
            raise TrackValidationError(
                f"{track_id}: duplicate weekdays"
            )

    # Validate optional fixed time label

    if "time" in track:

        value = track["time"]

        if (
            not isinstance(value, str)
            or not value.strip()
            or "\n" in value
            or "\r" in value
        ):
            raise TrackValidationError(
                f"{track_id}: invalid time label"
            )

    # Validate optional prerequisite

    if "prerequisite" in track:

        prerequisite = track["prerequisite"]

        if (
            not isinstance(prerequisite, str)
            or not TRACK_ID_PATTERN.fullmatch(prerequisite)
        ):
            raise TrackValidationError(
                f"{track_id}: invalid prerequisite"
            )

        if prerequisite == track_id:
            raise TrackValidationError(
                f"{track_id}: cannot depend on itself"
            )

    # Validate optional classification keywords

    if "keywords" in track:

        keywords = track["keywords"]

        if (
            not isinstance(keywords, list)
            or not keywords
            or any(
                not isinstance(keyword, str)
                or not keyword.strip()
                for keyword in keywords
            )
        ):
            raise TrackValidationError(
                f"{track_id}: invalid keywords"
            )

        normalized = [
            keyword.strip().casefold()
            for keyword in keywords
        ]

        if len(normalized) != len(set(normalized)):
            raise TrackValidationError(
                f"{track_id}: duplicate keywords"
            )


    # Validate preserved completion history

    if "completed_before_archive" in track:

        if type(track["completed_before_archive"]) is not bool:

            raise TrackValidationError(
                f"{track_id}: completed_before_archive "
                "must be a boolean"
            )

        if track["status"] != "archived":

            raise TrackValidationError(
                f"{track_id}: completion history flag "
                "is only permitted for archived tracks"
            )

    return track


# ==========================================================
# Prerequisite validation
# ==========================================================

def validate_dependencies(tracks):

    by_id = {
        track["id"]: track
        for track in tracks
    }

    for track in tracks:

        prerequisite = track.get("prerequisite")

        if prerequisite and prerequisite not in by_id:
            raise TrackValidationError(
                f"{track['id']}: unknown prerequisite "
                f"{prerequisite}"
            )

    # Detect circular prerequisites

    for track in tracks:

        visited = set()

        current = track["id"]

        while current:

            if current in visited:
                raise TrackValidationError(
                    f"Circular prerequisite involving {current}"
                )

            visited.add(current)

            current = by_id[current].get(
                "prerequisite"
            )


# ==========================================================
# Full configuration validation
# ==========================================================

def validate_config(config):

    if not isinstance(config, dict):
        raise TrackValidationError(
            "Learning configuration must be an object"
        )

    for field in ("start_date", "timezone", "tracks"):

        if field not in config:
            raise TrackValidationError(
                f"Missing configuration field: {field}"
            )

    validate_date(
        config["start_date"],
        "start_date"
    )

    timezone = config["timezone"]

    if not isinstance(timezone, str):
        raise TrackValidationError(
            "Timezone must be a string"
        )

    try:
        ZoneInfo(timezone)

    except (ZoneInfoNotFoundError, ValueError) as exc:

        raise TrackValidationError(
            f"Invalid timezone: {timezone}"
        ) from exc

    tracks = config["tracks"]

    if not isinstance(tracks, list):
        raise TrackValidationError(
            "Tracks must be a list"
        )

    identifiers = set()

    for track in tracks:

        validate_track(track)

        track_id = track["id"]

        if track_id in identifiers:
            raise TrackValidationError(
                f"Duplicate track ID: {track_id}"
            )

        identifiers.add(track_id)

    validate_dependencies(tracks)

    return config


# ==========================================================
# Configuration loading
# ==========================================================

def load_config(path=CONFIG_PATH):

    path = Path(path)

    with path.open(encoding="utf-8") as file:
        config = json.load(file)

    return validate_config(config)





# ==========================================================
# Track retrieval
# ==========================================================

def list_tracks(config, status=None):
    """Return independent copies of matching tracks."""

    validate_config(config)

    if status is not None:

        if (
            not isinstance(status, str)
            or status not in VALID_STATUSES
        ):
            raise TrackValidationError(
                f"Invalid status filter: {status}"
            )

    return copy.deepcopy([
        track
        for track in config["tracks"]
        if status is None or track["status"] == status
    ])


def get_track(config, track_id):
    """Return an independent copy of a track."""

    validate_config(config)

    for track in config["tracks"]:

        if track["id"] == track_id:
            return copy.deepcopy(track)

    raise TrackValidationError(
        f"Track not found: {track_id}"
    )


# ==========================================================
# Track creation
# ==========================================================

def add_track(config, track):
    """Add a track without modifying the original config."""

    validate_config(config)
    validate_track(track)

    updated = copy.deepcopy(config)

    updated["tracks"].append(
        copy.deepcopy(track)
    )

    return validate_config(updated)


# ==========================================================
# Track modification
# ==========================================================

EDITABLE_FIELDS = frozenset({
    "name",
    "status",
    "minutes",
    "start",
    "end",
    "weekdays",
    "time",
    "prerequisite",
    "keywords"
})


OPTIONAL_FIELDS = frozenset({
    "start",
    "end",
    "weekdays",
    "time",
    "prerequisite",
    "keywords"
})



def update_track(config, track_id, changes):
    """Update an existing track using validated changes."""

    validate_config(config)

    if not isinstance(changes, dict):
        raise TrackValidationError(
            "Track changes must be an object"
        )

    if "id" in changes:
        raise TrackValidationError(
            "Track IDs cannot be modified"
        )

    for field in changes:

        if field not in EDITABLE_FIELDS:
            raise TrackValidationError(
                f"Unsupported editable field: {field}"
            )

    updated = copy.deepcopy(config)

    for track in updated["tracks"]:

        if track["id"] != track_id:
            continue

        previous_status = track["status"]

        previously_completed = (
            previous_status == "completed"
            or (
                previous_status == "archived"
                and track.get(
                    "completed_before_archive", False
                )
            )
        )

        for field, value in changes.items():

            if value is None and field in OPTIONAL_FIELDS:

                track.pop(field, None)

            else:

                track[field] = copy.deepcopy(value)

        # Preserve completion when archiving a completed track.

        if track["status"] == "archived":

            if previously_completed:

                track["completed_before_archive"] = True

            else:

                track.pop(
                    "completed_before_archive",
                    None
                )

        else:

            # Leaving archived status resets the archive flag.

            track.pop(
                "completed_before_archive",
                None
            )

        return validate_config(updated)

    raise TrackValidationError(
        f"Track not found: {track_id}"
    )



# ==========================================================
# Track status management
# ==========================================================

def set_track_status(config, track_id, status):
    """Change track status without removing its history."""

    return update_track(
        config,
        track_id,
        {"status": status}
    )


# ==========================================================
# Safe configuration persistence
# ==========================================================

def save_config(config, path=CONFIG_PATH):
    """Validate and atomically replace a JSON config file."""

    validate_config(config)

    path = Path(path)

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_path = Path(file.name)

            json.dump(
                config,
                file,
                indent=2,
                ensure_ascii=False
            )

            file.write("\n")

            file.flush()

            os.fsync(file.fileno())

        # Preserve permissions of an existing config file.
        if path.exists():

            os.chmod(
                temporary_path,
                stat.S_IMODE(path.stat().st_mode)
            )

        # Replace the destination only after a successful write.
        os.replace(
            temporary_path,
            path
        )

    finally:

        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink()

    return path


# ==========================================================
# Learning track scheduling
# ==========================================================

def is_completed(track):
    """Return whether a track satisfies a prerequisite."""

    return (
        track["status"] == "completed"
        or (
            track["status"] == "archived"
            and track.get(
                "completed_before_archive", False
            )
        )
    )


def _eligibility_reason(config, track, day, by_id):
    """Evaluate an already validated learning track."""

    if day < dt.date.fromisoformat(
        config["start_date"]
    ):
        return "not_started"

    if track["status"] != "active":
        return track["status"]

    prerequisite = track.get("prerequisite")

    if prerequisite:

        required_track = by_id[prerequisite]

        if not is_completed(required_track):
            return "prerequisite_pending"

    if "start" in track:

        start = dt.date.fromisoformat(
            track["start"]
        )

        if day < start:
            return "before_start"

    if "end" in track:

        end = dt.date.fromisoformat(
            track["end"]
        )

        if day > end:
            return "after_end"

    if day.weekday() not in track.get(
        "weekdays", list(range(7))
    ):
        return "weekday_excluded"

    if day.weekday() == 6:
        return "rest_day"

    return "eligible"


def eligibility_reason(config, track_id, day):
    """Return the scheduling eligibility reason for a track."""

    validate_config(config)

    by_id = {
        track["id"]: track
        for track in config["tracks"]
    }

    if track_id not in by_id:

        raise TrackValidationError(
            f"Track not found: {track_id}"
        )

    return _eligibility_reason(
        config,
        by_id[track_id],
        day,
        by_id
    )


def is_track_eligible(config, track_id, day):
    """Return whether a learning track should be scheduled."""

    return eligibility_reason(
        config,
        track_id,
        day
    ) == "eligible"


def get_scheduled_tracks(config, day):
    """Return all eligible tracks in configuration order."""

    validate_config(config)

    by_id = {
        track["id"]: track
        for track in config["tracks"]
    }

    scheduled = [

        track

        for track in config["tracks"]

        if _eligibility_reason(
            config,
            track,
            day,
            by_id
        ) == "eligible"

    ]

    return copy.deepcopy(scheduled)

# ==========================================================
# Command-line interface
# ==========================================================

STATUS_COMMANDS = {
    "activate": "active",
    "pause": "paused",
    "resume": "active",
    "complete": "completed",
    "archive": "archived"
}


def parse_json_object(value):
    """Parse a JSON object supplied through the CLI."""

    try:

        result = json.loads(value)

    except json.JSONDecodeError as exc:

        raise argparse.ArgumentTypeError(
            f"Invalid JSON: {exc}"
        ) from exc

    if not isinstance(result, dict):

        raise argparse.ArgumentTypeError(
            "Expected a JSON object"
        )

    return result


def create_parser():
    """Create the learning track command-line parser."""

    parser = argparse.ArgumentParser(
        description="Manage Robotics and AI learning tracks"
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help="Path to learning configuration"
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True
    )

    # List tracks

    list_parser = commands.add_parser(
        "list",
        help="List learning tracks"
    )

    list_parser.add_argument(
        "--status",
        choices=sorted(VALID_STATUSES)
    )

    # Show individual track

    show_parser = commands.add_parser(
        "show",
        help="Display track details"
    )

    show_parser.add_argument("track_id")

    # Validate configuration

    commands.add_parser(
        "validate",
        help="Validate learning configuration"
    )

    # Add track

    add_parser = commands.add_parser(
        "add",
        help="Create a learning track"
    )

    add_parser.add_argument(
        "--data",
        type=parse_json_object,
        required=True,
        help="New track as a JSON object"
    )

    add_parser.add_argument(
        "--apply",
        action="store_true",
        help="Save changes to configuration"
    )

    # Edit track

    edit_parser = commands.add_parser(
        "edit",
        help="Update an existing learning track"
    )

    edit_parser.add_argument("track_id")

    edit_parser.add_argument(
        "--data",
        type=parse_json_object,
        required=True,
        help="Fields to update as a JSON object"
    )

    edit_parser.add_argument(
        "--apply",
        action="store_true",
        help="Save changes to configuration"
    )

    # Status management commands

    for command, status in STATUS_COMMANDS.items():

        status_parser = commands.add_parser(
            command,
            help=f"Set track status to {status}"
        )

        status_parser.add_argument("track_id")

        status_parser.add_argument(
            "--apply",
            action="store_true",
            help="Save changes to configuration"
        )

    return parser


# ==========================================================
# Terminal output
# ==========================================================

def print_tracks(tracks):
    """Display learning tracks in a readable table."""

    print(
        f"{'ID':16} "
        f"{'STATUS':12} "
        f"{'MINUTES':>7}  "
        "NAME"
    )

    print("-" * 85)

    for track in tracks:

        print(
            f"{track['id']:16} "
            f"{track['status']:12} "
            f"{track['minutes']:>7}  "
            f"{track['name']}"
        )

    print("-" * 85)

    print(f"Total tracks: {len(tracks)}")


def print_track(track):
    """Display detailed track information."""

    print(
        json.dumps(
            track,
            indent=2,
            ensure_ascii=False
        )
    )


# ==========================================================
# Command execution
# ==========================================================

def main(argv=None):
    """Execute a learning track management command."""

    parser = create_parser()

    args = parser.parse_args(argv)

    try:

        config = load_config(args.config)

        command = args.command

        # Read-only commands

        if command == "validate":

            print("Configuration validation: PASSED")
            print(f"Total tracks: {len(config['tracks'])}")

            return 0

        if command == "list":

            print_tracks(
                list_tracks(config, args.status)
            )

            return 0

        if command == "show":

            print_track(
                get_track(config, args.track_id)
            )

            return 0

        # Modification commands

        if command == "add":

            updated = add_track(
                config,
                args.data
            )

            track_id = args.data["id"]

        elif command == "edit":

            track_id = args.track_id

            updated = update_track(
                config,
                track_id,
                args.data
            )

        else:

            track_id = args.track_id

            updated = set_track_status(
                config,
                track_id,
                STATUS_COMMANDS[command]
            )

        # Avoid unnecessary file writes

        if updated == config:

            print("No changes required.")

            return 0

        # Persist only after explicit approval

        if args.apply:

            save_config(
                updated,
                args.config
            )

            print("Changes saved successfully.")

        else:

            print("PREVIEW MODE — no changes saved.")

        print()

        print_track(
            get_track(updated, track_id)
        )

        if not args.apply:

            print()
            print("Use --apply to save these changes.")

        return 0

    except (ValueError, OSError) as exc:

        print(
            f"Error: {exc}",
            file=sys.stderr
        )

        return 1


# ==========================================================
# Application entry point
# ==========================================================

if __name__ == "__main__":

    raise SystemExit(main())
