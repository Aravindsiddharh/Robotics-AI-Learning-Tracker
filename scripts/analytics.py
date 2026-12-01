
import argparse
import datetime as dt
import json

from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

if __package__:

    from .progress import calculate_progress
    from .commits import calculate_statistics

else:

    from progress import calculate_progress
    from commits import calculate_statistics


ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"

PROGRESS_FILE = DATA_DIR / "progress.json"

COMMITS_FILE = DATA_DIR / "commits.json"

OUTPUT_FILE = DATA_DIR / "analytics.json"

CONFIG_FILE = ROOT / "config/learning.json"


# ==========================================================
# Load JSON data
# ==========================================================

def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


# ==========================================================
# Calculate percentage safely
# ==========================================================

def percentage(numerator, denominator):

    if not denominator:
        return None

    return round(
        numerator / denominator * 100,
        2
    )


# ==========================================================
# Determine whether learning activity occurred
# ==========================================================

def is_active(record):

    return (
        record["completed_tasks"] > 0
        or (record["actual_minutes"] or 0) > 0
    )


# ==========================================================
# Learning consistency and streaks
# ==========================================================

def calculate_consistency(records):

    scheduled = sorted(
        [
            record
            for record in records
            if record["planned_minutes"] > 0
        ],
        key=lambda record: record["date"]
    )

    active = sum(
        is_active(record)
        for record in scheduled
    )

    current_streak = 0
    longest_streak = 0

    for record in scheduled:

        if is_active(record):

            current_streak += 1

            longest_streak = max(
                longest_streak,
                current_streak
            )

        else:

            current_streak = 0

    return {
        "scheduled_learning_days": len(scheduled),

        "active_scheduled_days": active,

        "inactive_scheduled_days": (
            len(scheduled) - active
        ),

        "consistency_percentage": percentage(
            active,
            len(scheduled)
        ),

        "current_streak": current_streak,

        "longest_streak": longest_streak
    }


# ==========================================================
# Study time analytics
# ==========================================================

def calculate_time_analytics(records):

    planned = sum(
        record["planned_minutes"]
        for record in records
    )

    reported = [
        record for record in records
        if record["actual_minutes"] is not None
    ]

    actual = sum(
        record["actual_minutes"]
        for record in reported
    )

    reported_planned = sum(
        record["planned_minutes"]
        for record in reported
    )

    scheduled = [
        record for record in records
        if record["planned_minutes"] > 0
    ]

    missing = sum(
        record["actual_minutes"] is None
        for record in scheduled
    )

    return {
        "planned_minutes": planned,

        "reported_actual_minutes": actual,

        "planned_hours": round(planned / 60, 2),

        "actual_hours": round(actual / 60, 2),

        "schedule_adherence_percentage": percentage(
            actual,
            reported_planned
        ),

        "days_with_reported_hours": len(reported),

        "scheduled_days_missing_hours": missing,

        "reporting_coverage_percentage": percentage(
            len(scheduled) - missing,
            len(scheduled)
        )
    }


# ==========================================================
# Legacy learning task classification
# ==========================================================

def classify_legacy_task(description):
    """Provide compatibility with older learning records."""

    text = description.lower()

    rules = [
        (
            "math",
            ["mathematics", "math for ml"]
        ),
        (
            "isaac",
            ["isaac sim", "isaac"]
        ),
        (
            "fleet",
            ["fleet", "multi-robot", "multi robot",
             "jazzy", "humble"]
        ),
        (
            "dl",
            ["deep learning"]
        ),
        (
            "ml",
            ["machine learning", "regression"]
        ),
        (
            "robotics",
            ["robotics coursera", "robotics"]
        ),
        (
            "sdc",
            ["self-driving", "self driving"]
        ),
        (
            "cv",
            ["opencv"]
        ),
        (
            "vision",
            ["computer vision", "vision"]
        ),
        (
            "git",
            ["github", "git documentation"]
        ),
        (
            "review",
            ["weekly review", "revision"]
        ),
        (
            "rest",
            ["rest", "catch-up", "catch up"]
        )
    ]

    for track, keywords in rules:

        if any(keyword in text for keyword in keywords):

            return track

    return "other"


# ==========================================================
# Configuration-driven learning task classification
# ==========================================================

def classify_task(description, config=None, track_id=None):
    """Classify tasks using stable IDs and configured metadata."""

    # Permanent identifiers have the highest priority.

    if isinstance(track_id, str) and track_id.strip():

        return track_id.strip()

    text = description.strip().lower()

    # Handle system-generated activities.

    if text.startswith(
        "rest / optional revision"
    ):

        return "rest"

    if text.startswith("weekly review"):

        return "review"

    # Configuration-driven classification.

    if config is not None:

        tracks = config.get("tracks", [])

        name_matches = []

        for track in tracks:

            name = track["name"].strip().lower()

            if name and (
                text == name
                or text.startswith(name + " — ")
                or text.startswith(name + " (")
            ):

                name_matches.append((
                    len(name),
                    track["id"]
                ))

        # Prefer the longest matching configured name.

        if name_matches:

            name_matches.sort(
                key=lambda item: (
                    -item[0],
                    item[1]
                )
            )

            return name_matches[0][1]

        # Match configurable classification keywords.

        keyword_matches = []

        for track in tracks:

            for keyword in track.get("keywords", []):

                normalized = keyword.strip().lower()

                if normalized and normalized in text:

                    keyword_matches.append((
                        len(normalized),
                        track["id"]
                    ))

        # Prefer more specific, longer keywords.

        if keyword_matches:

            keyword_matches.sort(
                key=lambda item: (
                    -item[0],
                    item[1]
                )
            )

            return keyword_matches[0][1]

    # Backward compatibility for older learning records.

    return classify_legacy_task(description)


# ==========================================================
# Individual learning track performance
# ==========================================================

def calculate_track_analytics(records, config=None):

    tracks = defaultdict(
        lambda: {
            "total_tasks": 0,
            "completed_tasks": 0,
            "pending_tasks": 0,
            "planned_minutes": 0
        }
    )

    for record in records:

        for task in record.get("tasks", []):

            track = classify_task(
                task["description"],
                config=config,
                track_id=task.get("track_id")
            )

            values = tracks[track]

            values["total_tasks"] += 1

            values["planned_minutes"] += (
                task["planned_minutes"] or 0
            )

            if task["completed"]:

                values["completed_tasks"] += 1

            else:

                values["pending_tasks"] += 1

    for values in tracks.values():

        values["completion_percentage"] = percentage(
            values["completed_tasks"],
            values["total_tasks"]
        )

    return dict(sorted(tracks.items()))


# ==========================================================
# Pending task backlog
# ==========================================================

def calculate_backlog(records, config=None):

    backlog = []

    for record in records:

        for task in record.get("tasks", []):

            if task["completed"]:
                continue

            track = classify_task(
                task["description"],
                config=config,
                track_id=task.get("track_id")
            )

            if track == "rest":
                continue

            backlog.append({
                "date": record["date"],
                "issue_number": record["issue_number"],
                "track": track,
                "description": task["description"],
                "planned_minutes": task["planned_minutes"],
                "issue_state": record["state"]
            })

    return sorted(
        backlog,
        key=lambda item: item["date"]
    )


# ==========================================================
# Combine daily learning and development activity
# ==========================================================

def calculate_daily_activity(records, commits):

    daily = {}

    for record in records:

        date = record["date"]

        daily[date] = {
            "date": date,

            "planned_minutes": record["planned_minutes"],

            "actual_minutes": record["actual_minutes"],

            "completed_tasks": record["completed_tasks"],

            "pending_tasks": record["pending_tasks"],

            "completion_percentage": (
                record["completion_percentage"]
            ),

            "commits": 0
        }

    commit_counts = Counter(
        record["date"]
        for record in commits
    )

    for date, count in commit_counts.items():

        if date not in daily:

            daily[date] = {
                "date": date,
                "planned_minutes": None,
                "actual_minutes": None,
                "completed_tasks": None,
                "pending_tasks": None,
                "completion_percentage": None,
                "commits": 0
            }

        daily[date]["commits"] = count

    return [
        daily[date]
        for date in sorted(daily)
    ]


# ==========================================================
# Unified analytics engine
# ==========================================================

def build_analytics(records, commits, today, config=None):

    records = [
        record for record in records
        if dt.date.fromisoformat(record["date"]) <= today
    ]

    commits = [
        record for record in commits
        if dt.date.fromisoformat(record["date"]) <= today
    ]

    return {
        "as_of_date": today.isoformat(),

        "learning": calculate_progress(records),

        "consistency": calculate_consistency(records),

        "time_management": calculate_time_analytics(records),

        "learning_tracks": calculate_track_analytics(
            records,
            config=config
        ),

        "technical_development": calculate_statistics(
            commits,
            today
        ),

        "backlog": calculate_backlog(
            records,
            config=config
        ),

        "daily_activity": calculate_daily_activity(
            records,
            commits
        ),

        "data_quality": {
            "daily_records_without_task_details": sum(
                "tasks" not in record
                for record in records
            )
        }
    }


# ==========================================================
# Main application
# ==========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--save",
        action="store_true",
        help="Save data/analytics.json"
    )

    args = parser.parse_args()

    config = load_json(CONFIG_FILE)

    progress = load_json(PROGRESS_FILE)

    commit_data = load_json(COMMITS_FILE)

    today = dt.datetime.now(
        ZoneInfo(config["timezone"])
    ).date()

    start = dt.date.fromisoformat(
        config["start_date"]
    )

    records = [
        record
        for record in progress["daily_records"]
        if dt.date.fromisoformat(record["date"]) >= start
    ]

    commits = [
        record
        for record in commit_data["commits"]
        if dt.date.fromisoformat(record["date"]) >= start
    ]

    analytics = build_analytics(
        records,
        commits,
        today,
        config=config
    )

    output = json.dumps(
        analytics,
        indent=4,
        ensure_ascii=False
    )

    print(output)

    if args.save:

        OUTPUT_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        OUTPUT_FILE.write_text(
            output + "\n",
            encoding="utf-8"
        )

        print(f"\nAnalytics saved to {OUTPUT_FILE}")


if __name__ == "__main__":

    main()
