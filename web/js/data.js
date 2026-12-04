
export async function loadData() {

    const paths = {
        analytics: "../data/analytics.json",
        progress: "../data/progress.json",
        commits: "../data/commits.json",
        learning: "../config/learning.json",
        repositories: "../config/repositories.json"
    };

    const entries = await Promise.all(

        Object.entries(paths).map(async ([key, path]) => {

            const response = await fetch(path, {
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error(
                    `${path}: HTTP ${response.status}`
                );
            }

            return [key, await response.json()];
        })
    );

    return Object.fromEntries(entries);
}


// ==========================================================
// Date and timezone management
// ==========================================================

export function todayInTimezone(timezone) {

    const parts = new Intl.DateTimeFormat("en-CA", {
        timeZone: timezone,
        year: "numeric",
        month: "2-digit",
        day: "2-digit"
    }).formatToParts(new Date());

    const values = Object.fromEntries(
        parts.map(part => [part.type, part.value])
    );

    return `${values.year}-${values.month}-${values.day}`;
}


export function getDateRange(period, today, startDate) {

    let start = startDate;

    if (period === "today") {
        start = today;
    }

    if (period === "week") {

        const date = new Date(`${today}T00:00:00Z`);

        const day = date.getUTCDay();

        date.setUTCDate(
            date.getUTCDate() - ((day + 6) % 7)
        );

        start = date.toISOString().slice(0, 10);
    }

    if (period === "month") {
        start = `${today.slice(0, 7)}-01`;
    }

    if (start < startDate) {
        start = startDate;
    }

    return { start, end: today };
}


// ==========================================================
// Legacy learning task classification
// ==========================================================

export function classifyLegacyTask(description) {

    const text = description.toLowerCase();

    const rules = [
        ["math", ["mathematics", "math for ml"]],
        ["isaac", ["isaac sim", "isaac"]],
        ["fleet", ["fleet", "multi-robot",
                   "multi robot", "jazzy", "humble"]],
        ["dl", ["deep learning"]],
        ["ml", ["machine learning", "regression"]],
        ["robotics", ["robotics coursera", "robotics"]],
        ["sdc", ["self-driving", "self driving"]],
        ["cv", ["opencv"]],
        ["vision", ["computer vision", "vision"]],
        ["git", ["github", "git documentation"]],
        ["review", ["weekly review", "revision"]],
        ["rest", ["rest", "catch-up", "catch up"]]
    ];

    for (const [track, keywords] of rules) {

        if (keywords.some(word => text.includes(word))) {
            return track;
        }
    }

    return "other";
}


// ==========================================================
// Deterministic classification match comparison
// ==========================================================

function compareMatches(a, b) {

    // Prefer longer names or keywords.

    if (a.length !== b.length) {
        return b.length - a.length;
    }

    // Match Python's alphabetical track ID ordering.

    if (a.id < b.id) {
        return -1;
    }

    if (a.id > b.id) {
        return 1;
    }

    return 0;
}


// ==========================================================
// Configuration-driven learning task classification
// ==========================================================

export function classifyTask(
    description,
    config = null,
    trackId = null
) {

    // Permanent identifiers have the highest priority.

    if (
        typeof trackId === "string" &&
        trackId.trim()
    ) {

        return trackId.trim();
    }

    const text = description.trim().toLowerCase();

    // Handle system-generated activities.

    if (
        text.startsWith("rest / optional revision")
    ) {

        return "rest";
    }

    if (text.startsWith("weekly review")) {

        return "review";
    }

    // Configuration-driven classification.

    if (config !== null) {

        const tracks = config.tracks || [];

        const nameMatches = [];

        for (const track of tracks) {

            const name = track.name
                .trim()
                .toLowerCase();

            if (name && (

                text === name ||

                text.startsWith(name + " — ") ||

                text.startsWith(name + " (")

            )) {

                nameMatches.push({
                    length: Array.from(name).length,
                    id: track.id
                });
            }
        }

        // Prefer the longest configured name.

        if (nameMatches.length > 0) {

            nameMatches.sort(compareMatches);

            return nameMatches[0].id;
        }

        // Match configurable keywords.

        const keywordMatches = [];

        for (const track of tracks) {

            for (const keyword of track.keywords || []) {

                const normalized = keyword
                    .trim()
                    .toLowerCase();

                if (
                    normalized &&
                    text.includes(normalized)
                ) {

                    keywordMatches.push({
                        length: Array.from(normalized).length,
                        id: track.id
                    });
                }
            }
        }

        // Prefer the longest configured keyword.

        if (keywordMatches.length > 0) {

            keywordMatches.sort(compareMatches);

            return keywordMatches[0].id;
        }
    }

    // Backward compatibility with older records.

    return classifyLegacyTask(description);
}


// ==========================================================
// Determine prerequisite completion
// ==========================================================

export function isTrackCompleted(track) {

    if (!track) {

        return false;
    }

    return (

        track.status === "completed" ||

        (
            track.status === "archived" &&
            track.completed_before_archive === true
        )
    );
}


// ==========================================================
// Determine effective learning track status
// ==========================================================

export function trackStatus(track, today, config) {

    const status = track.status ?? "backlog";

    // Explicit lifecycle statuses take precedence.

    if (status !== "active") {

        return status;
    }

    // Check prerequisite completion.

    if (track.prerequisite) {

        const required = (config.tracks || []).find(
            item => item.id === track.prerequisite
        );

        if (!isTrackCompleted(required)) {

            return "blocked";
        }
    }

    // Respect the global learning start date.

    if (
        config.start_date &&
        today < config.start_date
    ) {

        return "scheduled";
    }

    // Respect the individual track start date.

    if (track.start && today < track.start) {

        return "scheduled";
    }

    // Respect the individual track end date.

    if (track.end && today > track.end) {

        return "schedule ended";
    }

    return "active";
}

// ==========================================================
// Safe percentage calculation
// ==========================================================

export function percentage(value, total) {

    return total > 0
        ? (value / total) * 100
        : null;
}


// ==========================================================
// Filter and aggregate dashboard data
// ==========================================================

export function filterData(
    data,
    period,
    today = todayInTimezone(data.learning.timezone)
) {

    const range = getDateRange(
        period,
        today,
        data.learning.start_date
    );

    const withinRange = record =>
        record.date >= range.start &&
        record.date <= range.end;

    const records = (
        data.progress.daily_records || []
    ).filter(withinRange);

    const commits = (
        data.commits.commits || []
    ).filter(withinRange);

    const completed = records.reduce(
        (sum, r) => sum + r.completed_tasks, 0
    );

    const total = records.reduce(
        (sum, r) => sum + r.total_tasks, 0
    );

    const planned = records.reduce(
        (sum, r) => sum + r.planned_minutes, 0
    );

    const reported = records.filter(
        r => r.actual_minutes != null
    );

    const actual = reported.reduce(
        (sum, r) => sum + r.actual_minutes, 0
    );

    const reportedPlanned = reported.reduce(
        (sum, r) => sum + r.planned_minutes, 0
    );

    const scheduled = records
        .filter(r => r.planned_minutes > 0)
        .sort((a, b) => a.date.localeCompare(b.date));

    const isActive = r =>
        r.completed_tasks > 0 ||
        (r.actual_minutes || 0) > 0;

    const active = scheduled.filter(isActive).length;

    let streak = 0;
    let longestStreak = 0;

    for (const record of scheduled) {

        streak = isActive(record) ? streak + 1 : 0;

        longestStreak = Math.max(
            streak, longestStreak
        );
    }

    // Dynamic identifiers must not collide with
    // inherited JavaScript object properties.

    const tracks = Object.create(null);

    const backlog = [];

    const byRepository = {};

    const daily = {};

    for (const record of records) {

        const day = daily[record.date] ||= {
            date: record.date,
            planned: 0,
            completedMinutes: 0,
            actual: null,
            completed: 0,
            pending: 0,
            commits: 0
        };

        day.planned += record.planned_minutes;

        if (record.actual_minutes != null) {

            day.actual =
                (day.actual || 0) + record.actual_minutes;
        }

        day.completed += record.completed_tasks;

        day.pending += record.pending_tasks;

        for (const task of record.tasks || []) {

            // Use permanent track IDs and configuration.

            const track = classifyTask(
                task.description,
                data.learning,
                task.track_id
            );

            const values = tracks[track] ||= {
                completed: 0,
                total: 0
            };

            values.total++;

            if (task.completed) {

                values.completed++;

                const minutes = task.planned_minutes;

                if (
                    Number.isFinite(minutes) &&
                    minutes >= 0
                ) {
                    day.completedMinutes += minutes;
                }

            } else if (track !== "rest") {

                backlog.push({
                    date: record.date,
                    issue: record.issue_number,
                    description: task.description,
                    track
                });
            }
        }
    }

    for (const commit of commits) {

        const repository = commit.repository;

        byRepository[repository] =
            (byRepository[repository] || 0) + 1;

        const day = daily[commit.date] ||= {
            date: commit.date,
            planned: null,
            completedMinutes: null,
            actual: null,
            completed: null,
            pending: null,
            commits: 0
        };

        day.commits++;
    }

    return {
        today,
        range,
        records,
        commits,
        tracks,
        backlog,
        byRepository,

        daily: Object.values(daily).sort(
            (a, b) => a.date.localeCompare(b.date)
        ),

        summary: {
            completed,
            total,
            pending: total - completed,

            completion: percentage(
                completed, total
            ),

            plannedHours: planned / 60,

            completedHours: Object.values(daily).reduce(
                (sum, day) =>
                    sum + (day.completedMinutes ?? 0),
                0
            ) / 60,

            actualHours: actual / 60,

            adherence: percentage(
                actual, reportedPlanned
            ),

            consistency: percentage(
                active, scheduled.length
            ),

            activeDays: active,

            streak,

            longestStreak,

            totalCommits: commits.length,

            activeRepositories:
                Object.keys(byRepository).length,

            developmentDays:
                new Set(commits.map(c => c.date)).size
        }
    };
}
