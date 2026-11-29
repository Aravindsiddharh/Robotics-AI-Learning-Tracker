
import argparse
import datetime as dt
import json
import re
import subprocess

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"

OUTPUT_FILE = DATA_DIR / "progress.json"


# ==========================================================
# GitHub CLI interface
# ==========================================================

def gh(*args):

    return subprocess.check_output(
        ["gh", *args],
        text=True
    )


# ==========================================================
# Retrieve daily learning issues
# ==========================================================


def fetch_issues(repo):

    # Retrieve all pages of GitHub issues
    raw_output = gh(
        "api",
        "--paginate",
        f"repos/{repo}/issues?state=all&per_page=100"
    )

    # Decode multiple JSON pages without --slurp
    decoder = json.JSONDecoder()

    pages = []

    remaining = raw_output.strip()

    while remaining:

        page, end = decoder.raw_decode(remaining)

        pages.append(page)

        remaining = remaining[end:].lstrip()

    issues = []

    for page in pages:

        for issue in page:

            # Exclude pull requests
            if "pull_request" in issue:
                continue

            labels = {
                label["name"]
                for label in issue.get("labels", [])
            }

            title = issue.get("title", "")

            # Exclude test issues
            if "automation-test" in labels:
                continue

            # Include daily learning issues only
            if "daily-learning" not in labels:
                continue

            if not re.fullmatch(
                r"Daily Learning — \d{4}-\d{2}-\d{2}",
                title
            ):
                continue

            issues.append(issue)

    return issues


# ==========================================================
# Extract progress from an individual issue
# ==========================================================


def parse_issue(issue):

    body = issue.get("body") or ""

    # Count only learning target checkboxes

    targets = body.split("## Daily report", 1)[0]

    task_details = []

    for match in re.finditer(
        r"^[ \t]*-\s+\[([ xX])\][ \t]+(.+)$",
        targets,
        re.MULTILINE
    ):

        checked, description = match.groups()

        # Extract permanent learning track identifier

        metadata = re.search(
            r"[ \t]*<!-- track:([a-z][a-z0-9_-]*) -->[ \t]*$",
            description
        )

        track_id = None

        if metadata:

            track_id = metadata.group(1)

            description = description[
                :metadata.start()
            ].rstrip()

        # Extract planned study duration

        duration = re.search(
            r"(\d+)\s*(?:minutes|min)\b",
            description,
            re.IGNORECASE
        )

        task_details.append({
            "description": description.strip(),
            "completed": checked.lower() == "x",
            "planned_minutes": (
                int(duration.group(1))
                if duration else None
            ),
            "track_id": track_id
        })

    # Calculate completed and pending tasks

    completed = len(
        re.findall(
            r"^\s*-\s+\[[xX]\]\s+",
            targets,
            re.MULTILINE
        )
    )

    pending = len(
        re.findall(
            r"^\s*-\s+\[ \]\s+",
            targets,
            re.MULTILINE
        )
    )

    total = completed + pending

    # Extract total planned study minutes

    planned_match = re.search(
        r"Planned study:\s*(\d+)\s*minutes",
        body
    )

    planned_minutes = (
        int(planned_match.group(1))
        if planned_match
        else 0
    )

    # Extract actual study minutes

    actual_match = re.search(
        r"^\s*-\s*Actual study minutes:"
        r"[ \t]*(\d+)[ \t]*$",
        body,
        re.MULTILINE
    )

    actual_minutes = (
        int(actual_match.group(1))
        if actual_match
        else None
    )

    percentage = (
        round(completed / total * 100, 2)
        if total
        else 0
    )

    date = issue["title"].split(" — ")[-1]

    return {
        "issue_number": issue["number"],
        "date": date,
        "state": issue["state"],
        "completed_tasks": completed,
        "pending_tasks": pending,
        "total_tasks": total,
        "completion_percentage": percentage,
        "planned_minutes": planned_minutes,
        "actual_minutes": actual_minutes,
        "tasks": task_details
    }



# ==========================================================
# Calculate overall progress
# ==========================================================

def calculate_progress(records):

    completed = sum(
        r["completed_tasks"] for r in records
    )

    pending = sum(
        r["pending_tasks"] for r in records
    )

    total = completed + pending

    planned = sum(
        r["planned_minutes"] for r in records
    )

    reported = [
        r for r in records
        if r["actual_minutes"] is not None
    ]

    actual = sum(
        r["actual_minutes"] for r in reported
    )

    fully_completed = sum(
        1 for r in records
        if r["total_tasks"] > 0
        and r["pending_tasks"] == 0
    )

    open_issues = sum(
        1 for r in records
        if r["state"] == "open"
    )

    return {
        "learning_days": sum(
            1 for r in records
            if r["planned_minutes"] > 0
        ),

        "daily_records": len(records),

        "fully_completed_days": fully_completed,

        "completed_tasks": completed,

        "pending_tasks": pending,

        "total_tasks": total,

        "completion_percentage": (
            round(completed / total * 100, 2)
            if total else 0
        ),

        "planned_study_hours": round(
            planned / 60, 2
        ),

        "actual_study_hours": round(
            actual / 60, 2
        ),

        "days_with_reported_hours": len(reported),

        "open_issues": open_issues
    }


# ==========================================================
# Main application
# ==========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--repo",
        required=True,
        help="GitHub owner/repository"
    )

    parser.add_argument(
        "--save",
        action="store_true",
        help="Save progress to data/progress.json"
    )

    args = parser.parse_args()

    issues = fetch_issues(args.repo)

    records = [
        parse_issue(issue)
        for issue in issues
    ]

    records.sort(
        key=lambda record: record["date"]
    )

    progress = {
        "summary": calculate_progress(records),
        "daily_records": records
    }

    output = json.dumps(
        progress,
        indent=4,
        ensure_ascii=False
    )

    print(output)

    if args.save:

        DATA_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        OUTPUT_FILE.write_text(
            output + "\n",
            encoding="utf-8"
        )

        print(
            f"\nProgress saved to {OUTPUT_FILE}"
        )


if __name__ == "__main__":
    main()
