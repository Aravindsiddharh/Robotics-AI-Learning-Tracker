
# Robotics & AI Learning Tracker

An automated personal learning management system for Robotics, Artificial Intelligence, Machine Learning and technical development.

**Learning commencement:** 1 December 2026

**Timezone:** Asia/Kolkata (IST)

## Learning Dashboard

<!-- DASHBOARD:START -->

**Learning begins on 01 December 2026.**

**Analytics as of:** 28 November 2026

### Overall Performance

| Metric | Value |
|---|---|
| Task completion | ░░░░░░░░░░ N/A |
| Completed tasks | 0 |
| Pending tasks | 0 |
| Planned study hours | 0.00 h |
| Reported study hours | 0.00 h |
| Schedule adherence | N/A |
| Learning consistency | N/A |
| Current learning streak | 0 days |
| Longest learning streak | 0 days |
| Technical commits | 0 |
| Active development days | 0 |

### Learning Tracks

| Learning track | Status | Study target | Completed | Progress |
|---|---|---|---:|---|
| Multi-robot fleet — Jazzy migration | Active | 90 min | 0/0 | ░░░░░░░░░░ N/A |
| Machine Learning | Active | 60 min | 0/0 | ░░░░░░░░░░ N/A |
| Robotics — Coursera | Active | 45 min | 0/0 | ░░░░░░░░░░ N/A |
| Mathematics for ML — Coursera | Active | 30 min | 0/0 | ░░░░░░░░░░ N/A |
| Isaac Sim Self-Driving Car | Scheduled | 240 min; Mon, Tue, Wed, Thu, Fri; 14:30–18:30 IST | 0/0 | ░░░░░░░░░░ N/A |
| GitHub documentation | Active | 15 min | 0/0 | ░░░░░░░░░░ N/A |
| Deep Learning | Blocked | 60 min | 0/0 | ░░░░░░░░░░ N/A |
| Self-Driving Cars Specialization — Coursera | Backlog | 60 min | 0/0 | ░░░░░░░░░░ N/A |
| OpenCV and Computer Vision | Backlog | 60 min | 0/0 | ░░░░░░░░░░ N/A |
| Vision-based robotics projects | Backlog | 60 min | 0/0 | ░░░░░░░░░░ N/A |

### Technical Repositories

| Repository | Track | Branches | Commits |
|---|---|---|---:|
| [Multi-kind-Robot-system](https://github.com/Aravindsiddharh/Multi-kind-Robot-system) | fleet | main, humble | 0 |
| [isaac-sim-Self-Driving-Car-pkg](https://github.com/Aravindsiddharh/isaac-sim-Self-Driving-Car-pkg) | isaac | main | 0 |
| [Linear-Regression](https://github.com/Aravindsiddharh/Linear-Regression) | ml | main | 0 |
| [Logistic-Regression](https://github.com/Aravindsiddharh/Logistic-Regression) | ml | main | 0 |
| [Artificial-Intelligence](https://github.com/Aravindsiddharh/Artificial-Intelligence) | ai | main | 0 |

**Commits today:** 0

**Commits this week:** 0

**Commits this month:** 0

### Pending Learning Tasks

**Total pending activities:** 0

No pending learning activities.

### Recent Learning Activity

No learning activity recorded yet.

### Data Quality

| Metric | Value |
|---|---:|
| Scheduled days missing study hours | 0 |
| Daily records without task details | 0 |
| Reporting coverage | N/A |

*Automatically generated from learning analytics by GitHub Actions.*

<!-- DASHBOARD:END -->

## Quick Access

- [Learning Management Board](https://github.com/users/Aravindsiddharh/projects/1)
- [Daily Learning Issues](../../issues)
- [GitHub Actions](../../actions)
- [Version History](CHANGELOG.md)
- [Learning Configuration](config/learning.json)
- [Tracked Repositories](config/repositories.json)

## System Features

- Automated daily learning checklists.
- GitHub Projects integration.
- Automatic learning progress tracking.
- Weekly and monthly learning reports.
- Cross-repository technical commit tracking.
- Unified learning performance analytics.
- Automatically generated README dashboard.

## Automation Schedule

All times are in IST.

| Time | Automation |
|---|---|
| 06:15 AM | Weekly and monthly reports |
| 07:00 AM | Daily learning tasks |
| 10:00 PM | Learning progress tracking |
| 10:15 PM | Technical commit tracking |
| 10:30 PM | Unified analytics and README dashboard |

Progress can also be refreshed when learning issues are modified.

Scheduled GitHub Actions executions can be delayed.

## Local Preview

```bash
python3 scripts/daily.py --date 2026-12-01

python3 scripts/analytics.py

python3 scripts/dashboard.py

python3 -m unittest discover -s tests -v
```

## Daily Use

1. Open the daily learning issue.
2. Check completed learning tasks.
3. Enter actual study minutes.
4. Record concepts learned and practical results.
5. Include relevant technical commit links.
6. Record blockers and upcoming targets.
7. Close the issue after reporting.

Do not publish confidential work, credentials or restricted course content.

## Configuration

Edit `config/learning.json` to manage learning tracks.

Supported statuses:

- `active`
- `blocked`
- `backlog`
- `completed`

After completing Machine Learning, mark it completed and explicitly activate Deep Learning.

Dates are inclusive. Weekdays are represented as integers from 0 (Monday) to 6 (Sunday).

Temporary Isaac Sim sessions stop after December 13, 2026. Expiration does not automatically mark the project completed.

The regular study target is four hours, with an additional four hours during the scheduled Isaac Sim sessions.

Sunday is rest. Saturday includes weekly review.

Edit `config/repositories.json` to manage technical repositories, branches and tracking preferences.

## Data Storage

| File | Purpose |
|---|---|
| `data/progress.json` | Daily learning records |
| `data/commits.json` | Technical development statistics |
| `data/analytics.json` | Unified performance analytics |

Weekly and monthly reports are stored under `reports/` when generated.

## Requirements

- Python 3.9 or newer
- Git
- GitHub CLI
- GitHub Issues and Actions enabled

No external Python dependencies are required.

## Privacy

This repository is intended for personal learning management.

Do not store passwords, access tokens, confidential source code or restricted company information.

A private repository is recommended.
