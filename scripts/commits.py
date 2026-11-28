
import argparse
import datetime as dt
import json
import subprocess

from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]

CONFIG_FILE = ROOT / "config/repositories.json"

OUTPUT_FILE = ROOT / "data/commits.json"


# ==========================================================
# GitHub API with backward-compatible pagination
# ==========================================================

def fetch_pages(endpoint):

    raw_output = subprocess.check_output(
        ["gh", "api", "--paginate", endpoint],
        text=True
    )

    decoder = json.JSONDecoder()

    remaining = raw_output.strip()

    records = []

    while remaining:

        page, end = decoder.raw_decode(remaining)

        records.extend(page)

        remaining = remaining[end:].lstrip()

    return records


# ==========================================================
# Retrieve repository commits
# ==========================================================

def fetch_commits(owner, repo, branch, author, since):

    params = urlencode({
        "sha": branch,
        "author": author,
        "since": since,
        "per_page": 100
    })

    endpoint = (
        f"repos/{owner}/{repo}/commits?{params}"
    )

    return fetch_pages(endpoint)


# ==========================================================
# Convert UTC timestamp into local date
# ==========================================================

def local_date(timestamp, timezone):

    value = dt.datetime.fromisoformat(
        timestamp.replace("Z", "+00:00")
    )

    return value.astimezone(
        ZoneInfo(timezone)
    ).date().isoformat()


# ==========================================================
# Normalize commit information
# ==========================================================

def parse_commit(item, repo, branch, track, timezone):

    metadata = item["commit"]

    timestamp = metadata["author"]["date"]

    return {
        "sha": item["sha"],
        "repository": repo,
        "branches": [branch],
        "track": track,
        "date": local_date(timestamp, timezone),
        "timestamp": timestamp,
        "message": metadata["message"].split("\n")[0],
        "url": item["html_url"]
    }


# ==========================================================
# Remove duplicate commits across branches
# ==========================================================

def deduplicate_commits(records):

    unique = {}

    for record in records:

        key = (
            record["repository"],
            record["sha"]
        )

        if key not in unique:

            unique[key] = {
                **record,
                "branches": list(record["branches"])
            }

        else:

            branches = (
                unique[key]["branches"]
                + record["branches"]
            )

            unique[key]["branches"] = sorted(
                set(branches)
            )

    return sorted(
        unique.values(),
        key=lambda record: (
            record["date"],
            record["timestamp"],
            record["repository"],
            record["sha"]
        ),
        reverse=True
    )


# ==========================================================
# Calculate contribution statistics
# ==========================================================

def calculate_statistics(records, today):

    repository_counts = Counter()

    track_counts = Counter()

    daily_counts = Counter()

    weekly_counts = Counter()

    monthly_counts = Counter()

    current_week_start = today - dt.timedelta(
        days=today.weekday()
    )

    current_month_start = today.replace(day=1)

    commits_today = 0

    commits_this_week = 0

    commits_this_month = 0

    for record in records:

        date = dt.date.fromisoformat(
            record["date"]
        )

        iso_year, iso_week, _ = date.isocalendar()

        week = f"{iso_year}-W{iso_week:02d}"

        month = date.strftime("%Y-%m")

        repository_counts[record["repository"]] += 1

        track_counts[record["track"]] += 1

        daily_counts[record["date"]] += 1

        weekly_counts[week] += 1

        monthly_counts[month] += 1

        if date == today:
            commits_today += 1

        if current_week_start <= date <= today:
            commits_this_week += 1

        if current_month_start <= date <= today:
            commits_this_month += 1

    return {
        "total_commits": len(records),

        "active_repositories": len(repository_counts),

        "active_development_days": len(daily_counts),

        "commits_today": commits_today,

        "commits_this_week": commits_this_week,

        "commits_this_month": commits_this_month,

        "by_repository": dict(
            sorted(repository_counts.items())
        ),

        "by_track": dict(
            sorted(track_counts.items())
        ),

        "by_day": dict(
            sorted(daily_counts.items())
        ),

        "by_week": dict(
            sorted(weekly_counts.items())
        ),

        "by_month": dict(
            sorted(monthly_counts.items())
        )
    }


# ==========================================================
# Collect commits from configured repositories
# ==========================================================

def collect_commits(config, start, today):

    records = []

    timezone = config["timezone"]

    local_start = dt.datetime.combine(
        start,
        dt.time.min,
        tzinfo=ZoneInfo(timezone)
    )

    since = local_start.astimezone(
        dt.timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    for repository in config["repositories"]:

        if not repository.get("enabled", True):
            continue

        name = repository["name"]

        track = repository["track"]

        for branch in repository["branches"]:

            print(f"Fetching {name}/{branch} ...")

            commits = fetch_commits(
                config["owner"],
                name,
                branch,
                config["author"],
                since
            )

            for commit in commits:

                record = parse_commit(
                    commit,
                    name,
                    branch,
                    track,
                    timezone
                )

                date = dt.date.fromisoformat(
                    record["date"]
                )

                if start <= date <= today:

                    records.append(record)

    return deduplicate_commits(records)


# ==========================================================
# Main application
# ==========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--since",
        help="Override start date for preview"
    )

    parser.add_argument(
        "--save",
        action="store_true",
        help="Save data/commits.json"
    )

    args = parser.parse_args()

    if args.since and args.save:

        parser.error(
            "--since is preview-only and cannot "
            "be combined with --save"
        )

    config = json.loads(
        CONFIG_FILE.read_text(encoding="utf-8")
    )

    today = dt.datetime.now(
        ZoneInfo(config["timezone"])
    ).date()

    start = dt.date.fromisoformat(
        args.since or config["start_date"]
    )

    enabled = [
        repository
        for repository in config["repositories"]
        if repository.get("enabled", True)
    ]

    records = []

    if today >= start:

        records = collect_commits(
            config,
            start,
            today
        )

    else:

        print("Learning plan has not started.")

    output = {
        "start_date": start.isoformat(),

        "tracked_repositories": len(enabled),

        "summary": calculate_statistics(
            records,
            today
        ),

        "commits": records
    }

    text = json.dumps(
        output,
        indent=4,
        ensure_ascii=False
    )

    print(text)

    if args.save:

        OUTPUT_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        OUTPUT_FILE.write_text(
            text + "\n",
            encoding="utf-8"
        )

        print(f"\nCommit data saved to {OUTPUT_FILE}")


if __name__ == "__main__":

    main()
