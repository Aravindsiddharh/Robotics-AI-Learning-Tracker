## v2.1.0 — Dynamic Learning Track Management (release candidate)

### Added

- Interactive track management with draft editing, lifecycle statuses, scheduling, prerequisites and classification keywords.
- Structured configuration change preview and verified JSON export.
- Authenticated receipt-based CLI preparation, recovery and explicit submission.
- Deterministic submission branches and verified commit reuse.
- Atomic receipt persistence and repository/destination locking.
- Asynchronous dashboard operation safeguards.

### Security and recovery

- Configuration fingerprints, protected track IDs and global schedule fields.
- Explicit authorization for remote writes, draft pull requests and manual merge only.
- Recovery after interruption and compatibility with legacy receipts.
- Linux advisory locks coordinate linked worktrees, not independent clones.

### Verification

- Development checkpoint `ab51889`: 699 Python and 401 JavaScript tests passed locally and in GitHub Actions.
- Live isolated Git preparation, deterministic reuse, receipt recovery and linked-worktree contention checks passed.
- Private integration repository: verified branch push, draft PR creation, recovery and repeated resume without duplicate PRs. Production remote branches and pull requests remained unchanged.

---

## v2.0.0 - 2026-11-28

### Added

- Interactive browser-based learning dashboard.
- Seven dashboard navigation pages.
- Overall learning performance indicators.
- Subject-wise learning progress visualization.
- Technical repository and commit analytics.
- Daily learning activity history.
- Pending task and upcoming learning track views.
- Weekly and monthly report navigation.
- Read-only learning configuration viewer.
- Daily, weekly, monthly and all-time date filtering.
- Native SVG study performance charts.
- Technical development activity charts.
- Persistent light and dark themes.
- Responsive desktop and mobile layouts.
- Local JSON data refresh functionality.
- JavaScript automated testing environment.
- Seventeen JavaScript data processing tests.
- Three chart rendering and HTML safety tests.
- Dedicated Python and JavaScript CI workflow.

### Improved

- Centralized visualization of learning analytics.
- Handling of empty learning records.
- Handling of missing study duration.
- Learning and repository data aggregation.
- Browser-based access to learning information.
- Project documentation and local usage instructions.
- Automated development validation.

### Fixed

- Missing JavaScript chart module initialization
  during dashboard development.
- Dashboard initialization after module loading.

### Security

- Localhost-only recommended dashboard hosting.
- Safe HTML escaping.
- No external frontend dependencies.
- Read-only continuous integration permissions.
- Isolated synthetic test data.

### Local Verification

- All 41 Python unit tests passed.
- All 20 JavaScript unit tests passed.
- All seven navigation pages verified.
- All seven manual functional tests passed.
- All ten populated sample dashboard tests passed.
- Production learning data remained unchanged.

### Known Limitations

- The interactive dashboard is read-only.
- Configuration changes require editing JSON files.
- Refresh reloads local data, not remote GitHub data.
- Learning track classification uses keywords.
- Learning streaks depend on recorded learning days.
- Node.js is required for frontend automated testing.

---


## v1.7.0 - 2026-11-28

### Added

- Automatically generated README learning dashboard.
- Overall learning performance summary.
- Subject-wise task completion progress bars.
- Dynamic learning track status display.
- Temporary learning schedule expiration handling.
- Repository-wise technical commit statistics.
- Pending task backlog summary.
- Recent daily learning activity.
- Data quality and reporting coverage indicators.
- Eleven dashboard unit tests.

### Improved

- Automatic dashboard generation after nightly analytics.
- Configuration-driven learning track display.
- Configuration-driven repository statistics.
- Safe preservation of existing README documentation.
- Prevention of unnecessary dashboard changes.
- Updated project documentation and quick-access links.

---

## v1.6.0 - 2026-11-28

### Added
- Unified learning performance analytics engine.
- Subject-wise task completion statistics.
- Learning consistency and streak calculations.
- Study duration and schedule adherence analytics.
- Pending task backlog tracking.
- Combined daily learning and technical activity.
- Data quality monitoring.
- Structured analytics.json data storage.
- Automated analytics refresh at 10:30 PM IST.
- Historical cloud commit preview mode.
- Eleven new analytics unit tests.

### Improved
- Extended progress parser with individual task details.
- Independent refresh of progress and commit data.
- Safe handling of missing study duration reports.
- Prevention of historical preview data contamination.

### Verified
- All 30 local unit tests passed.
- Successful local analytics JSON generation.
- Backward compatibility with existing reporting modules.## v1.6.0 - 2026-11-28

### Added
- Unified learning performance analytics engine.
- Subject-wise task completion statistics.
- Learning consistency and streak calculations.
- Study duration and schedule adherence analytics.
- Pending task backlog tracking.
- Combined daily learning and technical activity.
- Data quality monitoring.
- Structured analytics.json data storage.
- Automated analytics refresh at 10:30 PM IST.
- Historical cloud commit preview mode.
- Eleven new analytics unit tests.

### Improved
- Extended progress parser with individual task details.
- Independent refresh of progress and commit data.
- Safe handling of missing study duration reports.
- Prevention of historical preview data contamination.

### Verified
- All 30 local unit tests passed.
- Successful local analytics JSON generation.
- Backward compatibility with existing reporting modules.

---

## v1.5.0 - 2026-11-28

### Added
- Cross-repository technical commit tracking.
- Configurable repository and branch management.
- GitHub author-based commit filtering.
- Duplicate commit prevention across branches.
- UTC to IST timestamp conversion.
- Daily, weekly and monthly commit statistics.
- Repository-wise and learning-track-wise statistics.
- Historical preview mode.
- Automated commit tracking at 10:15 PM IST.
- Seven commit tracking unit tests.

### Verified
- Successful retrieval of 29 historical commits.
- API access to five public repositories.
- Multi-branch commit retrieval.
- All seven commit tracking unit tests passed.

### Security
- No additional personal access token required
  for the configured public repositories.
- Technical repositories are accessed read-only.
---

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
---

## v1.3.0 - 2026-11-28

### Added
- Automatic learning progress calculation.
- GitHub Issues data retrieval.
- Completed and pending task tracking.
- Planned and actual study hour tracking.
- Structured JSON progress storage.
- Automated progress update workflow.
- Five new progress tracking unit tests.

### Improved
- Backward compatibility of the progress tracker
  with GitHub CLI 2.45.0.
- Automatic exclusion of testing issues.

### Verified
- All six local unit tests passed.
- Progress data generation on Ubuntu.
---

## v1.2.0 - 2026-11-28

### Added
- GitHub Projects integration.
- Automatic addition of daily learning issues.
- Production and testing issue labels.
- Centralized learning management board.

### Verified
- Automatic GitHub Issue creation.
- Automatic issue labeling.
- Automatic GitHub Project item addition.
- Default Todo status.

### Configuration
- Production issues use the daily-learning label.
- Test issues use the automation-test label.
- Project automation excludes test issues.
---

# Changelog

## v1.1.1 - 2026-11-27

### Added
- Manual test-date input for GitHub Actions.
- Isolated test issue generation.

### Verified
- Automatic GitHub Issue creation.
- Temporary Isaac Sim schedule.
- Saturday weekly review.
- Sunday rest schedule.
- Duplicate issue prevention.
