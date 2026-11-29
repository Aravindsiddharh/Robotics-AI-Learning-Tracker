
import test from "node:test";
import assert from "node:assert/strict";

import {
    filterData,
    trackStatus
} from "../js/data.js";

import {
    createTrackDraft
} from "../js/track-editor.js";


// ==========================================================
// Independent historical data fixture
// ==========================================================

function sampleData() {

    return {

        analytics: {
            as_of_date: "2020-01-06"
        },

        learning: {

            start_date: "2020-01-06",

            timezone: "Asia/Kolkata",

            tracks: [

                {
                    id: "ml",
                    name: "Machine Learning",
                    status: "active",
                    minutes: 60,
                    keywords: [
                        "machine learning",
                        "regression"
                    ]
                },

                {
                    id: "robotics",
                    name: "Robotics",
                    status: "active",
                    minutes: 60,
                    keywords: ["robotics"]
                },

                {
                    id: "dl",
                    name: "Deep Learning",
                    status: "blocked",
                    minutes: 60,
                    prerequisite: "ml",
                    keywords: ["deep learning"]
                }
            ]
        },

        progress: {

            daily_records: [

                {
                    date: "2020-01-06",

                    issue_number: 100,

                    state: "open",

                    completed_tasks: 1,

                    pending_tasks: 1,

                    total_tasks: 2,

                    planned_minutes: 120,

                    actual_minutes: 75,

                    tasks: [

                        {
                            description:
                                "Machine Learning — 60 min",

                            completed: true,

                            planned_minutes: 60,

                            track_id: "ml"
                        },

                        {
                            description:
                                "Robotics — 60 min",

                            completed: false,

                            planned_minutes: 60,

                            track_id: "robotics"
                        }
                    ]
                }
            ]
        },

        commits: {

            commits: [

                {
                    sha: "abc123",

                    repository: "robotics-project",

                    branch: "main",

                    date: "2020-01-06",

                    timestamp:
                        "2020-01-06T10:00:00Z",

                    message:
                        "Implement robot navigation"
                }
            ]
        },

        repositories: {

            owner: "example",

            repositories: [

                {
                    name: "robotics-project",
                    track: "robotics",
                    branches: ["main"],
                    enabled: true
                }
            ]
        }
    };
}


// ==========================================================
// Effective dashboard data helper
// ==========================================================

function effectiveData(data, draft) {

    return {

        ...data,

        learning: draft.getConfig()
    };
}


function analytics(data, draft = null) {

    return filterData(

        draft
            ? effectiveData(data, draft)
            : data,

        "all"
    );
}


// ==========================================================
// Test 1 — Historical analytics baseline
// ==========================================================

test("Historical fixture produces nonzero analytics", () => {

    const data = sampleData();

    const view = analytics(data);

    assert.equal(view.summary.total, 2);

    assert.equal(view.summary.completed, 1);

    assert.equal(view.summary.pending, 1);

    assert.equal(view.summary.completion, 50);

    assert.equal(view.summary.plannedHours, 2);

    assert.equal(view.summary.actualHours, 1.25);

    assert.equal(view.summary.totalCommits, 1);

    assert.equal(view.backlog.length, 1);
});


// ==========================================================
// Test 2 — Duration changes preserve historical hours
// ==========================================================

test("Draft duration changes preserve recorded study hours", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.update("ml", {
        minutes: 120
    });

    const after = analytics(data, draft);

    assert.equal(

        after.summary.plannedHours,

        before.summary.plannedHours
    );

    assert.equal(

        after.summary.actualHours,

        before.summary.actualHours
    );

    assert.deepEqual(after.daily, before.daily);
});


// ==========================================================
// Test 3 — Track renaming preserves task associations
// ==========================================================

test("Renaming a draft track preserves historical progress", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.update("ml", {

        name: "Applied Machine Learning"
    });

    const after = analytics(data, draft);

    assert.deepEqual(

        after.tracks.ml,

        before.tracks.ml
    );

    assert.equal(after.tracks.ml.completed, 1);

    assert.equal(after.tracks.ml.total, 1);
});


// ==========================================================
// Test 4 — Paused tracks preserve historical progress
// ==========================================================

test("Pausing a draft track preserves historical task counts", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.setStatus("ml", "paused");

    const after = analytics(data, draft);

    assert.deepEqual(

        after.tracks.ml,

        before.tracks.ml
    );

    assert.deepEqual(

        after.summary,

        before.summary
    );
});


// ==========================================================
// Test 5 — Archived tracks preserve historical progress
// ==========================================================

test("Archiving a draft track preserves historical task counts", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.setStatus("ml", "completed");

    draft.setStatus("ml", "archived");

    const after = analytics(data, draft);

    assert.deepEqual(

        after.tracks.ml,

        before.tracks.ml
    );

    assert.deepEqual(

        after.summary,

        before.summary
    );
});


// ==========================================================
// Test 6 — Archived pending tasks remain in history
// ==========================================================

test("Archiving a track does not delete historical pending tasks", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.setStatus("robotics", "archived");

    const after = analytics(data, draft);

    assert.deepEqual(

        after.backlog,

        before.backlog
    );

    assert.equal(after.backlog.length, 1);

    assert.equal(

        after.backlog[0].track,

        "robotics"
    );
});


// ==========================================================
// Test 7 — New tracks do not fabricate progress
// ==========================================================

test("Adding a draft track does not create historical activity", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.add({

        id: "rl",

        name: "Reinforcement Learning",

        status: "backlog",

        minutes: 90,

        prerequisite: "ml"
    });

    const after = analytics(data, draft);

    assert.deepEqual(

        after.summary,

        before.summary
    );

    const progress = after.tracks.rl || {

        completed: 0,

        total: 0
    };

    assert.equal(progress.completed, 0);

    assert.equal(progress.total, 0);
});


// ==========================================================
// Test 8 — Permanent IDs override changed keywords
// ==========================================================

test("Changed draft keywords cannot override permanent task IDs", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.update("ml", {

        keywords: ["supervised learning"]
    });

    draft.update("robotics", {

        keywords: [
            "robotics",
            "machine learning"
        ]
    });

    const after = analytics(data, draft);

    assert.deepEqual(

        after.tracks.ml,

        before.tracks.ml
    );

    assert.deepEqual(

        after.tracks.robotics,

        before.tracks.robotics
    );
});


// ==========================================================
// Test 9 — Legacy records support dynamic classification
// ==========================================================

test("Legacy tasks can be reclassified using draft keywords", () => {

    const data = sampleData();

    const task =
        data.progress.daily_records[0].tasks[0];

    delete task.track_id;

    task.description = "Quantum policy optimization";

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.add({

        id: "optimization",

        name: "Optimization",

        status: "backlog",

        minutes: 60,

        keywords: [
            "quantum policy optimization"
        ]
    });

    const after = analytics(data, draft);

    assert.equal(

        before.tracks.other.total,

        1
    );

    assert.equal(

        after.tracks.optimization.total,

        1
    );

    assert.equal(

        after.tracks.optimization.completed,

        1
    );

    assert.equal(

        after.summary.total,

        before.summary.total
    );

    assert.equal(

        after.summary.completed,

        before.summary.completed
    );
});


// ==========================================================
// Test 10 — Prerequisites affect status, not history
// ==========================================================

test("Prerequisite changes preserve historical analytics", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.setStatus("dl", "active");

    const blockedConfig = draft.getConfig();

    const blockedTrack = blockedConfig.tracks.find(

        track => track.id === "dl"
    );

    assert.equal(

        trackStatus(
            blockedTrack,
            "2020-01-07",
            blockedConfig
        ),

        "blocked"
    );

    draft.setStatus("ml", "completed");

    const activeConfig = draft.getConfig();

    const activeTrack = activeConfig.tracks.find(

        track => track.id === "dl"
    );

    assert.equal(

        trackStatus(
            activeTrack,
            "2020-01-07",
            activeConfig
        ),

        "active"
    );

    const after = analytics(data, draft);

    assert.deepEqual(

        after.summary,

        before.summary
    );
});


// ==========================================================
// Test 11 — Technical development data remains unchanged
// ==========================================================

test("Draft configuration changes preserve commit analytics", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.update("robotics", {

        name: "Advanced Robotics",

        minutes: 120,

        status: "paused"
    });

    const after = analytics(data, draft);

    assert.equal(

        after.summary.totalCommits,

        before.summary.totalCommits
    );

    assert.equal(

        after.summary.activeRepositories,

        before.summary.activeRepositories
    );

    assert.deepEqual(

        after.byRepository,

        before.byRepository
    );

    assert.deepEqual(

        after.commits,

        before.commits
    );
});


// ==========================================================
// Test 12 — Reset restores original analytics
// ==========================================================

test("Reset restores original dashboard analytics", () => {

    const data = sampleData();

    const draft = createTrackDraft(data.learning);

    const before = analytics(data);

    draft.update("ml", {

        name: "Applied Machine Learning",

        minutes: 120,

        status: "paused"
    });

    draft.add({

        id: "rl",

        name: "Reinforcement Learning",

        status: "backlog",

        minutes: 90
    });

    draft.reset();

    const after = analytics(data, draft);

    assert.deepEqual(after, before);

    assert.equal(draft.hasChanges(), false);
});


// ==========================================================
// Test 13 — Original data remains immutable
// ==========================================================

test("Draft analytics never mutate original dashboard data", () => {

    const data = sampleData();

    const original = structuredClone(data);

    const draft = createTrackDraft(data.learning);

    draft.update("ml", {

        name: "Applied Machine Learning",

        minutes: 120,

        status: "completed"
    });

    draft.setStatus("robotics", "archived");

    draft.setStatus("dl", "active");

    draft.add({

        id: "rl",

        name: "Reinforcement Learning",

        status: "backlog",

        minutes: 90
    });

    analytics(data, draft);

    assert.deepEqual(data, original);

    assert.deepEqual(

        draft.getOriginal(),

        original.learning
    );
});
