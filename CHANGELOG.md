## v1.4.0 - 2026-11-28

### Added
- Automated weekly learning reports.
- Automated monthly learning reports.
- Historical Markdown report storage.
- Planned versus actual study duration analysis.
- Learning consistency and task completion summaries.
- Six new reporting unit tests.
- Scheduled report generation at 06:15 AM IST.

### Improved
- Reused existing progress calculation functions.
- Excluded periods before the learning start date.
- Prevented generation of empty reports.
- Upgraded GitHub checkout actions from v4 to v5.
- Shared concurrency control for progress and reports.

### Verified
- All 12 local unit tests passed.
- Weekly and monthly date boundary calculations.
- Report generation using simulated learning records.
- Correct handling of unavailable learning records.