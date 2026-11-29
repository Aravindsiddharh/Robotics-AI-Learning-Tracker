
import argparse
import datetime as dt
import json

from pathlib import Path

if __package__:

    from .tracks import is_completed

else:

    from tracks import is_completed


ROOT = Path(__file__).resolve().parents[1]

README_FILE = ROOT / "README.md"

ANALYTICS_FILE = ROOT / "data/analytics.json"

LEARNING_FILE = ROOT / "config/learning.json"

REPOSITORIES_FILE = ROOT / "config/repositories.json"

START_MARKER = "<!-- DASHBOARD:START -->"

END_MARKER = "<!-- DASHBOARD:END -->"


# ==========================================================
# Load JSON data
# ==========================================================

def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


# ==========================================================
# Format Markdown table values
# ==========================================================

def markdown_cell(value):

    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", " ")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


# ==========================================================
# Format percentage
# ==========================================================

def format_percentage(value):

    if value is None:

        return "N/A"

    return f"{value:.1f}%"


# ==========================================================
# Format study hours
# ==========================================================

def format_hours(value):

    if value is None:

        return "N/A"

    return f"{value:.2f} h"


# ==========================================================
# Generate progress bar
# ==========================================================

def progress_bar(value, width=10):

    if value is None:

        return "░" * width + " N/A"

    bounded = max(
        0,
        min(100, value)
    )

    filled = int(
        bounded / 100 * width
    )

    return (
        "█" * filled
        + "░" * (width - filled)
        + f" {value:.1f}%"
    )


# ==========================================================
# Determine learning track status
# ==========================================================


def effective_status(
    track,
    reference_date,
    tracks,
    start_date=None
):
    """Determine the effective lifecycle status of a track."""

    status = track.get("status", "backlog")

    # Explicit lifecycle statuses take precedence.

    if status != "active":

        return status.capitalize()

    # Check prerequisite completion.

    prerequisite = track.get("prerequisite")

    if prerequisite:

        required = next(
            (
                item
                for item in tracks
                if item["id"] == prerequisite
            ),
            None
        )

        if required is None or not is_completed(required):

            return "Blocked"

    # Respect the global learning start date.

    if start_date:

        if reference_date < dt.date.fromisoformat(start_date):

            return "Scheduled"

    # Respect the individual track start date.

    start = track.get("start")

    if start:

        if reference_date < dt.date.fromisoformat(start):

            return "Scheduled"

    # Respect the individual track end date.

    end = track.get("end")

    if end:

        if reference_date > dt.date.fromisoformat(end):

            return "Schedule ended"

    return "Active"


# ==========================================================
# Format configured study duration
# ==========================================================

def format_track_schedule(track):

    minutes = track.get("minutes", 0)

    result = f"{minutes} min"

    weekdays = track.get("weekdays")

    if weekdays is not None:

        names = [
            "Mon", "Tue", "Wed",
            "Thu", "Fri", "Sat", "Sun"
        ]

        days = ", ".join(
            names[day]
            for day in weekdays
        )

        result += f"; {days}"

    if track.get("time"):

        result += f"; {track['time']}"

    return result


# ==========================================================
# Generate overall learning summary
# ==========================================================

def generate_summary(analytics):

    learning = analytics.get("learning", {})

    consistency = analytics.get("consistency", {})

    time_data = analytics.get("time_management", {})

    technical = analytics.get("technical_development", {})

    total_tasks = learning.get("total_tasks", 0)

    completion = (
        learning.get("completion_percentage")
        if total_tasks > 0
        else None
    )

    rows = [
        (
            "Task completion",
            progress_bar(completion)
        ),
        (
            "Completed tasks",
            learning.get("completed_tasks", 0)
        ),
        (
            "Pending tasks",
            learning.get("pending_tasks", 0)
        ),
        (
            "Planned study hours",
            format_hours(
                time_data.get("planned_hours", 0)
            )
        ),
        (
            "Reported study hours",
            format_hours(
                time_data.get("actual_hours", 0)
            )
        ),
        (
            "Schedule adherence",
            format_percentage(
                time_data.get(
                    "schedule_adherence_percentage"
                )
            )
        ),
        (
            "Learning consistency",
            format_percentage(
                consistency.get(
                    "consistency_percentage"
                )
            )
        ),
        (
            "Current learning streak",
            f"{consistency.get('current_streak', 0)} days"
        ),
        (
            "Longest learning streak",
            f"{consistency.get('longest_streak', 0)} days"
        ),
        (
            "Technical commits",
            technical.get("total_commits", 0)
        ),
        (
            "Active development days",
            technical.get("active_development_days", 0)
        )
    ]

    lines = [
        "### Overall Performance",
        "",
        "| Metric | Value |",
        "|---|---|"
    ]

    for name, value in rows:

        lines.append(
            f"| {markdown_cell(name)} "
            f"| {markdown_cell(value)} |"
        )

    return "\n".join(lines)


# ==========================================================
# Generate subject-wise learning statistics
# ==========================================================

def generate_tracks(analytics, learning_config):

    tracks = learning_config.get("tracks", [])

    statistics = analytics.get("learning_tracks", {})

    reference_date = dt.date.fromisoformat(
        analytics["as_of_date"]
    )

    lines = [
        "### Learning Tracks",
        "",
        "| Learning track | Status | Study target | "
        "Completed | Progress |",
        "|---|---|---|---:|---|"
    ]

    for track in tracks:

        track_id = track["id"]

        values = statistics.get(track_id, {})

        total = values.get("total_tasks", 0)

        completed = values.get("completed_tasks", 0)

        completion = (
            values.get("completion_percentage")
            if total > 0
            else None
        )

        status = effective_status(
            track,
            reference_date,
            tracks,
            start_date=learning_config.get("start_date")
        )

        schedule = format_track_schedule(track)

        name = markdown_cell(track["name"])

        lines.append(
            f"| {name} "
            f"| {markdown_cell(status)} "
            f"| {markdown_cell(schedule)} "
            f"| {completed}/{total} "
            f"| {progress_bar(completion)} |"
        )

    return "\n".join(lines)


# ==========================================================
# Generate repository statistics
# ==========================================================

def generate_repositories(analytics, repository_config):

    technical = analytics.get(
        "technical_development",
        {}
    )

    counts = technical.get("by_repository", {})

    owner = repository_config["owner"]

    repositories = repository_config.get(
        "repositories",
        []
    )

    lines = [
        "### Technical Repositories",
        "",
        "| Repository | Track | Branches | Commits |",
        "|---|---|---|---:|"
    ]

    for repository in repositories:

        if not repository.get("enabled", True):

            continue

        name = repository["name"]

        track = repository.get("track", "other")

        branches = ", ".join(
            repository.get("branches", ["main"])
        )

        url = f"https://github.com/{owner}/{name}"

        count = counts.get(name, 0)

        lines.append(
            f"| [{markdown_cell(name)}]({url}) "
            f"| {markdown_cell(track)} "
            f"| {markdown_cell(branches)} "
            f"| {count} |"
        )

    lines.extend([
        "",
        f"**Commits today:** "
        f"{technical.get('commits_today', 0)}",
        "",
        f"**Commits this week:** "
        f"{technical.get('commits_this_week', 0)}",
        "",
        f"**Commits this month:** "
        f"{technical.get('commits_this_month', 0)}"
    ])

    return "\n".join(lines)


# ==========================================================
# Generate backlog statistics
# ==========================================================

def generate_backlog(analytics):

    backlog = analytics.get("backlog", [])

    lines = [
        "### Pending Learning Tasks",
        "",
        f"**Total pending activities:** {len(backlog)}",
        ""
    ]

    if not backlog:

        lines.append("No pending learning activities.")

        return "\n".join(lines)

    lines.extend([
        "| Date | Track | Learning issue |",
        "|---|---|---|"
    ])

    # Display only the ten oldest pending activities.

    ordered = sorted(
        backlog,
        key=lambda item: item["date"]
    )

    for task in ordered[:10]:

        issue = task["issue_number"]

        lines.append(
            f"| {markdown_cell(task['date'])} "
            f"| {markdown_cell(task['track'])} "
            f"| [#{issue}](../../issues/{issue}) |"
        )

    if len(backlog) > 10:

        lines.extend([
            "",
            f"Showing 10 of {len(backlog)} pending activities."
        ])

    return "\n".join(lines)


# ==========================================================
# Generate recent activity
# ==========================================================

def generate_recent_activity(analytics):

    activity = analytics.get("daily_activity", [])

    lines = [
        "### Recent Learning Activity",
        ""
    ]

    if not activity:

        lines.append("No learning activity recorded yet.")

        return "\n".join(lines)

    lines.extend([
        "| Date | Planned minutes | Actual minutes | "
        "Completed | Commits |",
        "|---|---:|---:|---:|---:|"
    ])

    def display(value):

        return "N/A" if value is None else str(value)

    recent = sorted(
        activity,
        key=lambda item: item["date"],
        reverse=True
    )[:7]

    for item in recent:

        lines.append(
            f"| {item['date']} "
            f"| {display(item.get('planned_minutes'))} "
            f"| {display(item.get('actual_minutes'))} "
            f"| {display(item.get('completed_tasks'))} "
            f"| {item.get('commits', 0)} |"
        )

    return "\n".join(lines)


# ==========================================================
# Generate data quality information
# ==========================================================

def generate_data_quality(analytics):

    quality = analytics.get("data_quality", {})

    time_data = analytics.get("time_management", {})

    return "\n".join([
        "### Data Quality",
        "",
        "| Metric | Value |",
        "|---|---:|",
        "| Scheduled days missing study hours | "
        f"{time_data.get('scheduled_days_missing_hours', 0)} |",
        "| Daily records without task details | "
        f"{quality.get('daily_records_without_task_details', 0)} |",
        "| Reporting coverage | "
        f"{format_percentage(time_data.get('reporting_coverage_percentage'))} |"
    ])


# ==========================================================
# Generate complete dashboard
# ==========================================================

def generate_dashboard(
    analytics,
    learning_config,
    repository_config
):

    reference_date = dt.date.fromisoformat(
        analytics["as_of_date"]
    )

    start_date = dt.date.fromisoformat(
        learning_config["start_date"]
    )

    if reference_date < start_date:

        status = (
            f"Learning begins on "
            f"{start_date.strftime('%d %B %Y')}."
        )

    else:

        status = "Learning plan is in progress."

    sections = [
        f"**{status}**",

        f"**Analytics as of:** "
        f"{reference_date.strftime('%d %B %Y')}",

        generate_summary(analytics),

        generate_tracks(
            analytics,
            learning_config
        ),

        generate_repositories(
            analytics,
            repository_config
        ),

        generate_backlog(analytics),

        generate_recent_activity(analytics),

        generate_data_quality(analytics),

        "*Automatically generated from learning "
        "analytics by GitHub Actions.*"
    ]

    return "\n\n".join(sections)


# ==========================================================
# Safely update only the dashboard section
# ==========================================================

def update_readme(content, dashboard):

    if content.count(START_MARKER) != 1:

        raise ValueError(
            "README must contain exactly one START marker."
        )

    if content.count(END_MARKER) != 1:

        raise ValueError(
            "README must contain exactly one END marker."
        )

    start = content.index(START_MARKER)

    end = content.index(END_MARKER)

    if start >= end:

        raise ValueError(
            "Dashboard markers are in the wrong order."
        )

    return (
        content[:start + len(START_MARKER)]
        + "\n\n"
        + dashboard.strip()
        + "\n\n"
        + content[end:]
    )


# ==========================================================
# Main application
# ==========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--save",
        action="store_true",
        help="Update the dashboard section in README.md"
    )

    args = parser.parse_args()

    analytics = load_json(ANALYTICS_FILE)

    learning_config = load_json(LEARNING_FILE)

    repository_config = load_json(REPOSITORIES_FILE)

    dashboard = generate_dashboard(
        analytics,
        learning_config,
        repository_config
    )

    if not args.save:

        print(dashboard)

        return

    original = README_FILE.read_text(
        encoding="utf-8"
    )

    updated = update_readme(
        original,
        dashboard
    )

    if updated == original:

        print("README dashboard is already up to date.")

        return

    README_FILE.write_text(
        updated,
        encoding="utf-8"
    )

    print("README dashboard updated successfully.")


if __name__ == "__main__":

    main()
