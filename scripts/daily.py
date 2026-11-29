
import argparse
import datetime as dt
import json
import subprocess
import sys

from pathlib import Path
from zoneinfo import ZoneInfo

if __package__:

    from .tracks import (
        get_scheduled_tracks,
        validate_config,
        load_config,
        TrackValidationError
    )

else:

    from tracks import (
        get_scheduled_tracks,
        validate_config,
        load_config,
        TrackValidationError
    )


ROOT = Path(__file__).resolve().parents[1]


# ==========================================================
# Generate daily learning schedule
# ==========================================================

def build(config, day):

    validate_config(config)

    if day < dt.date.fromisoformat(
        config["start_date"]
    ):
        return None

    tasks = []

    # Sunday: Rest and optional revision

    if day.weekday() == 6:

        tasks.append((
            "Rest / optional revision and catch-up",
            None,
            None
        ))

    else:

        # Retrieve tracks through the centralized scheduler.

        scheduled_tracks = get_scheduled_tracks(
            config,
            day
        )

        for track in scheduled_tracks:

            name = track["name"]

            if track.get("time"):

                name += f" ({track['time']})"

            tasks.append((
                name,
                track["minutes"],
                track["id"]
            ))

        # Saturday: Weekly review

        if day.weekday() == 5:

            tasks.append((
                "Weekly review: progress, blockers and next targets",
                None,
                None
            ))

    total_minutes = sum(
        minutes or 0
        for _, minutes, _ in tasks
    )

    title = f"Daily Learning — {day.isoformat()}"

    body = "\n".join([

        "## Targets",
        "",

        *[
            f"- [ ] {name}"
            + (
                f" — {minutes} min"
                if minutes is not None
                else ""
            )
            + (
                f" <!-- track:{track_id} -->"
                if track_id is not None
                else ""
            )

            for name, minutes, track_id in tasks
        ],

        "",

        f"Planned study: {total_minutes} minutes "
        "(flexible except fixed project block).",

        "",
        "## Daily report",
        "",
        "- Actual study minutes:",
        "- Concepts learned:",
        "- Practical results / commit links:",
        "- Blockers:",
        "- Next targets:",
        "",
        "Check off completed tasks and fill in the report before closing."

    ])

    return title, body


# ==========================================================
# GitHub CLI interface
# ==========================================================

def gh(*args):

    return subprocess.check_output(
        ["gh", *args],
        text=True
    )


# ==========================================================
# Main application
# ==========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--date",
        help="Preview or test an ISO date (YYYY-MM-DD)"
    )

    parser.add_argument(
        "--publish",
        action="store_true"
    )

    parser.add_argument(
        "--test",
        action="store_true",
        help="Publish an isolated test issue"
    )

    parser.add_argument(
        "--repo",
        help="owner/repository"
    )

    args = parser.parse_args()

    # Validate command-line arguments

    if args.publish and not args.repo:

        parser.error("--publish requires --repo")

    if args.publish and args.date and not args.test:

        parser.error(
            "Publishing a custom date requires --test"
        )

    if args.test and not (args.publish and args.date):

        parser.error(
            "--test requires --publish and --date"
        )

    # Load and validate configuration

    try:

        config = load_config(
            ROOT / "config" / "learning.json"
        )

    except (
        TrackValidationError,
        json.JSONDecodeError,
        OSError
    ) as exc:

        print(
            f"Learning configuration error: {exc}",
            file=sys.stderr
        )

        raise SystemExit(1)

    # Determine current or test date

    day = (
        dt.date.fromisoformat(args.date)
        if args.date
        else dt.datetime.now(
            ZoneInfo(config["timezone"])
        ).date()
    )

    result = build(config, day)

    if not result:

        print("Learning plan has not started.")
        return

    title, body = result

    # Preview mode

    if not args.publish:

        print(title, body, sep="\n\n")
        return

    # Isolate test issues from actual learning issues

    if args.test:

        title = f"[TEST] {title}"

        body = (
            "**TEST ISSUE — Not an actual learning log.**"
            "\n\n" + body
        )

    # Retrieve existing issues

    issues = json.loads(

        gh(
            "api",
            "--paginate",
            "--slurp",
            f"repos/{args.repo}/issues?state=all&per_page=100"
        )

    )

    # Prevent duplicate daily issues

    if any(

        issue["title"] == title
        and "pull_request" not in issue

        for page in issues
        for issue in page

    ):

        print("Daily issue already exists.")
        return

    # Select label based on execution mode

    label = (
        "automation-test"
        if args.test
        else "daily-learning"
    )

    # Create GitHub issue

    print(
        gh(
            "issue",
            "create",
            "--repo", args.repo,
            "--title", title,
            "--body", body,
            "--label", label
        )
    )


if __name__ == "__main__":
    main()
