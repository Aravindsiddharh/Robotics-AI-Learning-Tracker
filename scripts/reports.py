
import argparse
import datetime as dt
import json

from pathlib import Path
from zoneinfo import ZoneInfo

from progress import (
    fetch_issues,
    parse_issue,
    calculate_progress
)


ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = ROOT / "reports"

DATA_FILE = ROOT / "data/progress.json"

CONFIG_FILE = ROOT / "config/learning.json"


# ==========================================================
# Calculate previous completed week
# ==========================================================

def previous_week(day):

    current_monday = day - dt.timedelta(
        days=day.weekday()
    )

    start = current_monday - dt.timedelta(days=7)

    end = current_monday - dt.timedelta(days=1)

    return start, end


# ==========================================================
# Calculate previous completed month
# ==========================================================

def previous_month(day):

    current_month_start = day.replace(day=1)

    end = current_month_start - dt.timedelta(days=1)

    start = end.replace(day=1)

    return start, end


# ==========================================================
# Filter records by reporting period
# ==========================================================

def filter_records(records, start, end):

    return sorted(
        [
            record
            for record in records
            if start <= dt.date.fromisoformat(
                record["date"]
            ) <= end
        ],
        key=lambda record: record["date"]
    )


# ==========================================================
# Convert minutes into readable duration
# ==========================================================

def format_duration(minutes):

    if minutes is None:
        return "Not reported"

    hours, remaining = divmod(minutes, 60)

    return f"{hours}h {remaining}m"


# ==========================================================
# Generate Markdown report
# ==========================================================

def generate_report(records, start, end, period):

    selected = filter_records(
        records,
        start,
        end
    )

    summary = calculate_progress(selected)

    active_days = sum(
        1 for record in selected
        if (
            record["completed_tasks"] > 0
            or (record["actual_minutes"] or 0) > 0
        )
        and (
            record["planned_minutes"] > 0
            or (record["actual_minutes"] or 0) > 0
        )
    )

    lines = [

        f"# {period.capitalize()} Learning Report",

        "",

        f"**Period:** {start} to {end}",

        "",

        "## Performance Summary",

        "",

        "| Metric | Value |",
        "|---|---:|",

        f"| Scheduled learning days | {summary['learning_days']} |",

        f"| Active learning days | {active_days} |",

        f"| Daily records | {summary['daily_records']} |",

        f"| Fully completed days | {summary['fully_completed_days']} |",

        f"| Total tasks | {summary['total_tasks']} |",

        f"| Completed tasks | {summary['completed_tasks']} |",

        f"| Pending tasks | {summary['pending_tasks']} |",

        f"| Task completion | {summary['completion_percentage']}% |",

        f"| Planned study hours | {summary['planned_study_hours']} |",

        f"| Reported study hours | {summary['actual_study_hours']} |",

        f"| Days with reported hours | {summary['days_with_reported_hours']} |",

        f"| Open daily issues | {summary['open_issues']} |",

        "",

        "## Daily Performance",

        "",

        "| Date | Planned | Actual | Completed | Pending | Completion | Issue |",

        "|---|---:|---:|---:|---:|---:|---|"
    ]

    for record in selected:

        planned = format_duration(
            record["planned_minutes"]
        )

        actual = format_duration(
            record["actual_minutes"]
        )

        number = record["issue_number"]

        lines.append(

            f"| {record['date']} "

            f"| {planned} "

            f"| {actual} "

            f"| {record['completed_tasks']} "

            f"| {record['pending_tasks']} "

            f"| {record['completion_percentage']}% "

            f"| [#{number}](../../issues-link-placeholder) |"

        )

        # Use a relative repository issue reference
        lines[-1] = lines[-1].replace(
            f"[#{number}](../../issues-link-placeholder)",
            f"#{number}"
        )

    if not selected:

        lines.append(
            "| No records | — | — | — | — | — | — |"
        )

    lines.extend([

        "",

        "## Observations",

        "",

        "- Completion measures adherence to planned tasks.",

        "- Study hours are based on manually reported durations.",

        "- Missing study durations are not assumed to be zero.",

        "- Optional rest and review checkboxes are included in task statistics.",

        "- Test issues are excluded.",

        "",

        "---",

        "Automatically generated by Robotics-AI-Learning-Tracker.",

        ""

    ])

    return "\n".join(lines)


# ==========================================================
# Determine report filename
# ==========================================================

def report_path(period, start):

    if period == "weekly":

        iso_year, iso_week, _ = start.isocalendar()

        filename = f"{iso_year}-W{iso_week:02d}.md"

    elif period == "monthly":

        filename = start.strftime("%Y-%m") + ".md"

    else:

        raise ValueError(
            f"Unsupported period: {period}"
        )

    return REPORT_DIR / period / filename


# ==========================================================
# Load learning records
# ==========================================================

def load_records(repo=None):

    if repo:

        return [
            parse_issue(issue)
            for issue in fetch_issues(repo)
        ]

    data = json.loads(
        DATA_FILE.read_text(encoding="utf-8")
    )

    return data["daily_records"]


# ==========================================================
# Main application
# ==========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--period",
        choices=["weekly", "monthly", "all"],
        default="all"
    )

    parser.add_argument(
        "--date",
        help="Reference date in YYYY-MM-DD format"
    )

    parser.add_argument(
        "--repo",
        help="Fetch fresh records from GitHub"
    )

    parser.add_argument(
        "--save",
        action="store_true"
    )

    args = parser.parse_args()

    config = json.loads(
        CONFIG_FILE.read_text(encoding="utf-8")
    )

    day = (

        dt.date.fromisoformat(args.date)

        if args.date

        else dt.datetime.now(
            ZoneInfo(config["timezone"])
        ).date()

    )

    learning_start = dt.date.fromisoformat(
        config["start_date"]
    )

    records = load_records(args.repo)

    periods = []

    if args.period in ["weekly", "all"]:

        start, end = previous_week(day)

        periods.append(
            ("weekly", start, end)
        )

    if args.period in ["monthly", "all"]:

        start, end = previous_month(day)

        periods.append(
            ("monthly", start, end)
        )

    for period, start, end in periods:

        # Ignore periods before learning began
        if end < learning_start:

            print(
                f"Skipping {period} report: "
                "learning plan has not started."
            )

            continue

        selected = filter_records(
            records,
            max(start, learning_start),
            end
        )

        if not selected:

            print(
                f"Skipping {period} report: "
                "no learning records available."
            )

            continue

        report = generate_report(
            selected,
            max(start, learning_start),
            end,
            period
        )

        print(report)

        if args.save:

            path = report_path(period, start)

            path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            path.write_text(
                report,
                encoding="utf-8"
            )

            print(f"Report saved to {path}")


if __name__ == "__main__":

    main()
