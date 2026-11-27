# Robotics & AI Learning Tracker

Start: 1 December 2026. Daily GitHub issues at approximately 07:00 IST. No external Python dependencies.

## Local preview

```bash
python3 scripts/daily.py --date 2026-12-01
python3 -m unittest discover -s tests -v
```

## Setup

Push this folder to the default branch of an empty GitHub repository with Issues and Actions enabled. The workflow uses the built-in GITHUB_TOKEN with issues write permission. Manual runs before December 1 safely skip issue creation. Scheduled runs can be delayed.

## Daily use

Open the daily issue, check completed tasks, enter actual time and commit links, and close it after reporting. Do not publish confidential work or restricted course content. A private repository is recommended for personal logs.

## Upgrade

Edit config/learning.json to add tracks or update statuses. Valid statuses: active, blocked, backlog, completed. After completing ML, mark it completed and explicitly set DL to active (the prerequisite is also checked). Dates are inclusive; weekdays are 0=Monday through 6=Sunday. Temporary Isaac Sim sessions stop after December 13; this does not mark the project completed. The regular target is four hours, with another four hours during the fixed Isaac block. Sunday is rest; Saturday adds review. Adjust minutes to suit your availability.

This starter creates daily issues only. Automatic analytics, cross-repository commits, and dashboard updates are future features. GitHub issue publication has not been tested against a live repository here.
