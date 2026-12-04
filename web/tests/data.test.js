
import test from "node:test";
import assert from "node:assert/strict";

import {
    getDateRange,
    classifyTask,
    percentage,
    filterData
} from "../js/data.js";


// ==========================================================
// Isolated sample learning records
// ==========================================================

const TODAY = "2026-12-07";

const START = "2026-12-01";


function sampleData() {

    return {

        learning: {
            start_date: START,
            timezone: "Asia/Kolkata"
        },

        progress: {

            daily_records: [

                {
                    date: "2026-12-01",
                    issue_number: 101,
                    planned_minutes: 150,
                    actual_minutes: 120,
                    completed_tasks: 1,
                    pending_tasks: 1,
                    total_tasks: 2,

                    tasks: [
                        {
                            description:
                                "Multi-robot fleet — 90 min",
                            completed: true,
                            planned_minutes: 90
                        },
                        {
                            description:
                                "Machine Learning — 60 min",
                            completed: false,
                            planned_minutes: 60
                        }
                    ]
                },

                {
                    date: "2026-12-02",
                    issue_number: 102,
                    planned_minutes: 60,
                    actual_minutes: null,
                    completed_tasks: 0,
                    pending_tasks: 1,
                    total_tasks: 1,

                    tasks: [
                        {
                            description:
                                "Machine Learning — 60 min",
                            completed: false,
                            planned_minutes: 60
                        }
                    ]
                },

                {
                    date: "2026-12-07",
                    issue_number: 103,
                    planned_minutes: 45,
                    actual_minutes: 45,
                    completed_tasks: 1,
                    pending_tasks: 0,
                    total_tasks: 1,

                    tasks: [
                        {
                            description:
                                "Robotics Coursera — 45 min",
                            completed: true,
                            planned_minutes: 45
                        }
                    ]
                }

            ]
        },

        commits: {

            commits: [

                {
                    sha: "commit001",
                    repository: "Multi-kind-Robot-system",
                    track: "fleet",
                    date: "2026-12-01"
                },

                {
                    sha: "commit002",
                    repository: "Linear-Regression",
                    track: "ml",
                    date: "2026-12-01"
                },

                {
                    sha: "commit003",
                    repository: "Multi-kind-Robot-system",
                    track: "fleet",
                    date: "2026-12-07"
                }

            ]
        }
    };
}


// ==========================================================
// DATE RANGE TESTS
// ==========================================================

test("All-time date range", () => {

    const range = getDateRange(
        "all", TODAY, START
    );

    assert.deepEqual(range, {
        start: "2026-12-01",
        end: "2026-12-07"
    });

});


test("Today date range", () => {

    const range = getDateRange(
        "today", TODAY, START
    );

    assert.deepEqual(range, {
        start: "2026-12-07",
        end: "2026-12-07"
    });

});


test("Weekly range starts on Monday", () => {

    const range = getDateRange(
        "week", "2026-12-10", START
    );

    assert.deepEqual(range, {
        start: "2026-12-07",
        end: "2026-12-10"
    });

});


test("Monthly date range", () => {

    const range = getDateRange(
        "month", "2027-01-15", START
    );

    assert.deepEqual(range, {
        start: "2027-01-01",
        end: "2027-01-15"
    });

});


test("Learning start date and future records", () => {

    const data = sampleData();

    const range = getDateRange(
        "week", "2026-12-02", START
    );

    assert.equal(
        range.start,
        "2026-12-01"
    );

    const view = filterData(
        data, "all", "2026-11-28"
    );

    assert.equal(view.records.length, 0);
    assert.equal(view.commits.length, 0);

});


// ==========================================================
// SUBJECT CLASSIFICATION TESTS
// ==========================================================

test("Fleet and ROS migration classification", () => {

    assert.equal(
        classifyTask("Multi-robot fleet"),
        "fleet"
    );

    assert.equal(
        classifyTask("ROS 2 Jazzy migration"),
        "fleet"
    );

});


test("Machine learning and mathematics classification", () => {

    assert.equal(
        classifyTask("Machine Learning"),
        "ml"
    );

    assert.equal(
        classifyTask("Mathematics for ML"),
        "math"
    );

    assert.equal(
        classifyTask("Deep Learning"),
        "dl"
    );

});


test("Isaac Sim and GitHub classification", () => {

    assert.equal(
        classifyTask("Isaac Sim Self-Driving Car"),
        "isaac"
    );

    assert.equal(
        classifyTask("GitHub documentation"),
        "git"
    );

    assert.equal(
        classifyTask("OpenCV"),
        "cv"
    );

});


// ==========================================================
// LEARNING STATISTICS TESTS
// ==========================================================

test("Percentage calculations", () => {

    assert.equal(
        percentage(3, 4),
        75
    );

    assert.equal(
        percentage(0, 4),
        0
    );

    assert.equal(
        percentage(0, 0),
        null
    );

});


test("Overall task completion statistics", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(view.summary.completed, 2);
    assert.equal(view.summary.total, 4);
    assert.equal(view.summary.pending, 2);
    assert.equal(view.summary.completion, 50);

    assert.equal(
        view.tracks.fleet.completed, 1
    );

    assert.equal(
        view.tracks.ml.total, 2
    );

});


test("Daily and weekly filtering", () => {

    const data = sampleData();

    const daily = filterData(
        data, "today", TODAY
    );

    const weekly = filterData(
        data, "week", TODAY
    );

    const monthly = filterData(
        data, "month", TODAY
    );

    assert.equal(daily.records.length, 1);

    assert.equal(
        daily.summary.completion, 100
    );

    assert.equal(weekly.records.length, 1);
    assert.equal(monthly.records.length, 3);

});


// ==========================================================
// STUDY TIME TESTS
// ==========================================================

test("Planned and actual study duration", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(
        view.summary.plannedHours, 4.25
    );

    assert.equal(
        view.summary.actualHours, 2.75
    );

    assert.equal(
        view.summary.adherence,
        165 / 195 * 100
    );

});


test("Missing study duration is not treated as zero", () => {

    const data = sampleData();

    data.progress.daily_records = [

        data.progress.daily_records[1]

    ];

    const view = filterData(
        data, "all", TODAY
    );

    assert.equal(
        view.summary.adherence, null
    );

    assert.equal(
        view.daily[0].actual, null
    );

});


// ==========================================================
// TECHNICAL DEVELOPMENT TESTS
// ==========================================================

test("Repository-wise commit statistics", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(
        view.summary.totalCommits, 3
    );

    assert.equal(
        view.summary.activeRepositories, 2
    );

    assert.equal(
        view.summary.developmentDays, 2
    );

    assert.equal(
        view.byRepository["Multi-kind-Robot-system"],
        2
    );

    assert.equal(
        view.byRepository["Linear-Regression"],
        1
    );

});


test("Commit date filtering and daily aggregation", () => {

    const view = filterData(
        sampleData(), "today", TODAY
    );

    assert.equal(
        view.summary.totalCommits, 1
    );

    assert.equal(view.daily.length, 1);

    assert.equal(
        view.daily[0].commits, 1
    );

});


// ==========================================================
// LEARNING CONSISTENCY TEST
// ==========================================================

test("Learning consistency and streak calculation", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(
        view.summary.activeDays, 2
    );

    assert.equal(
        view.summary.consistency,
        2 / 3 * 100
    );

    assert.equal(view.summary.streak, 1);

    assert.equal(
        view.summary.longestStreak, 1
    );

});


// ==========================================================
// BACKLOG TEST
// ==========================================================

test("Incomplete learning tasks appear in backlog", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(view.backlog.length, 2);

    assert.ok(
        view.backlog.every(
            task => task.track === "ml"
        )
    );

    assert.equal(
        view.backlog[0].issue, 101
    );

});


// ==========================================================
// COMPLETED TASK DURATION TESTS — V2.2.1
// ==========================================================

test("Completed hours include only checked tasks", () => {
    const view = filterData(sampleData(), "all", TODAY);

    assert.equal(view.summary.completedHours, 2.25);
});

test("Daily completed durations are calculated correctly", () => {
    const view = filterData(sampleData(), "all", TODAY);

    assert.equal(
        view.daily.find(
            day => day.date === "2026-12-01"
        ).completedMinutes,
        90
    );

    assert.equal(
        view.daily.find(
            day => day.date === "2026-12-02"
        ).completedMinutes,
        0
    );

    assert.equal(
        view.daily.find(
            day => day.date === "2026-12-07"
        ).completedMinutes,
        45
    );
});

test("Completed hours respect the selected date range", () => {
    const view = filterData(sampleData(), "today", TODAY);

    assert.equal(view.summary.completedHours, 0.75);
});

test("Unchecking a task reduces completed hours", () => {
    const data = sampleData();
    const record = data.progress.daily_records[0];

    record.tasks[0].completed = false;
    record.completed_tasks = 0;
    record.pending_tasks = 2;

    const view = filterData(data, "all", TODAY);

    assert.equal(view.summary.completedHours, 0.75);
});

test("Missing completed task duration is handled safely", () => {
    const data = sampleData();

    delete data.progress.daily_records[0]
        .tasks[0].planned_minutes;

    const view = filterData(data, "all", TODAY);

    assert.equal(view.summary.completedHours, 0.75);
});

test("Invalid completed task durations are ignored", () => {
    for (const invalid of [-90, NaN, Infinity, null, "90"]) {
        const data = sampleData();

        data.progress.daily_records[0]
            .tasks[0].planned_minutes = invalid;

        const view = filterData(data, "all", TODAY);

        assert.equal(view.summary.completedHours, 0.75);
    }
});

test("Completed duration remains separate from actual hours", () => {
    const view = filterData(sampleData(), "all", TODAY);

    assert.equal(view.summary.completedHours, 2.25);
    assert.equal(view.summary.actualHours, 2.75);
});

test("Commit-only dates have no completed study duration", () => {
    const data = sampleData();

    data.commits.commits.push({
        sha: "commit004",
        repository: "Example",
        track: "fleet",
        date: "2026-12-05"
    });

    const view = filterData(data, "all", TODAY);

    const day = view.daily.find(
        item => item.date === "2026-12-05"
    );

    assert.equal(day.completedMinutes, null);
    assert.equal(view.summary.completedHours, 2.25);
});
