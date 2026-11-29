
import test from "node:test";
import assert from "node:assert/strict";

import {
    classifyTask,
    classifyLegacyTask,
    filterData
} from "../js/data.js";


// ==========================================================
// Independent learning configuration
// ==========================================================

function sampleConfig() {

    return {
        start_date: "2026-12-01",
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
                name: "Robotics — Coursera",
                status: "active",
                minutes: 45,
                keywords: ["robotics"]
            },

            {
                id: "vision",
                name: "Vision-based robotics projects",
                status: "backlog",
                minutes: 60,
                keywords: [
                    "computer vision",
                    "vision"
                ]
            },

            {
                id: "cv",
                name: "OpenCV and Computer Vision",
                status: "backlog",
                minutes: 60,
                keywords: ["opencv"]
            },

            {
                id: "isaac",
                name: "Isaac Sim Self-Driving Car",
                status: "active",
                minutes: 240,
                keywords: ["isaac"]
            },

            {
                id: "sdc",
                name: "Self-Driving Cars Specialization",
                status: "backlog",
                minutes: 60,
                keywords: ["self-driving"]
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
    };
}


// ==========================================================
// Independent historical learning records
// ==========================================================

function sampleData() {

    return {

        learning: sampleConfig(),

        progress: {

            daily_records: [

                {
                    date: "2026-12-01",
                    issue_number: 100,
                    state: "open",
                    planned_minutes: 105,
                    actual_minutes: 90,
                    completed_tasks: 1,
                    pending_tasks: 1,
                    total_tasks: 2,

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
                                "Applied AI — 45 min",
                            completed: false,
                            planned_minutes: 45,
                            track_id: "ml"
                        }
                    ]
                }
            ]
        },

        commits: {
            commits: []
        }
    };
}


const TODAY = "2026-12-01";


// ==========================================================
// Permanent identifier tests
// ==========================================================

test("Permanent track identifier is authoritative", () => {

    assert.equal(
        classifyTask(
            "Applied AI",
            sampleConfig(),
            "ml"
        ),
        "ml"
    );

});


test("Identifier overrides conflicting description", () => {

    assert.equal(
        classifyTask(
            "Deep Learning",
            sampleConfig(),
            "ml"
        ),
        "ml"
    );

});


test("Identifier works without configuration", () => {

    assert.equal(
        classifyTask(
            "Renamed learning activity",
            null,
            "ml"
        ),
        "ml"
    );

});


test("Unknown historical identifier is preserved", () => {

    assert.equal(
        classifyTask(
            "Historical activity",
            sampleConfig(),
            "old-track"
        ),
        "old-track"
    );

});


// ==========================================================
// Configured name tests
// ==========================================================

test("Configured exact name matching", () => {

    assert.equal(
        classifyTask(
            "Machine Learning",
            sampleConfig()
        ),
        "ml"
    );

});


test("Configured name with planned duration", () => {

    assert.equal(
        classifyTask(
            "Machine Learning — 60 min",
            sampleConfig()
        ),
        "ml"
    );

});


test("Configured name with fixed time", () => {

    assert.equal(
        classifyTask(
            "Isaac Sim Self-Driving Car " +
            "(14:30–18:30 IST) — 240 min",
            sampleConfig()
        ),
        "isaac"
    );

});


test("Vision name overrides robotics keyword", () => {

    assert.equal(
        classifyTask(
            "Vision-based robotics projects",
            sampleConfig()
        ),
        "vision"
    );

});


test("OpenCV name overrides vision keyword", () => {

    assert.equal(
        classifyTask(
            "OpenCV and Computer Vision",
            sampleConfig()
        ),
        "cv"
    );

});


// ==========================================================
// Keyword and classification priority tests
// ==========================================================

test("Configured keyword classification", () => {

    assert.equal(
        classifyTask(
            "Linear regression practice",
            sampleConfig()
        ),
        "ml"
    );

});


test("Case-insensitive classification", () => {

    assert.equal(
        classifyTask(
            "MACHINE LEARNING",
            sampleConfig()
        ),
        "ml"
    );

});


test("Longest matching keyword takes priority", () => {

    assert.equal(
        classifyTask(
            "Computer vision and robotics practice",
            sampleConfig()
        ),
        "vision"
    );

});


test("Longest configured name takes priority", () => {

    const config = sampleConfig();

    config.tracks.push({
        id: "advanced-ml",
        name: "Machine Learning — Advanced",
        status: "active",
        minutes: 60
    });

    assert.equal(
        classifyTask(
            "Machine Learning — Advanced — 60 min",
            config
        ),
        "advanced-ml"
    );

});


test("Equal keyword lengths use alphabetical ID", () => {

    const config = sampleConfig();

    config.tracks.push(

        {
            id: "z-track",
            name: "First activity",
            keywords: ["shared keyword"]
        },

        {
            id: "a-track",
            name: "Second activity",
            keywords: ["shared keyword"]
        }
    );

    assert.equal(
        classifyTask(
            "Practice shared keyword",
            config
        ),
        "a-track"
    );

});


// ==========================================================
// Dynamic track tests
// ==========================================================

test("New dynamic track name is recognized", () => {

    const config = sampleConfig();

    config.tracks.push({
        id: "rl",
        name: "Reinforcement Learning",
        status: "active",
        minutes: 45,
        keywords: ["q-learning"]
    });

    assert.equal(
        classifyTask(
            "Reinforcement Learning",
            config
        ),
        "rl"
    );

});


test("New dynamic track keyword is recognized", () => {

    const config = sampleConfig();

    config.tracks.push({
        id: "rl",
        name: "Reinforcement Learning",
        status: "active",
        minutes: 45,
        keywords: ["q-learning"]
    });

    assert.equal(
        classifyTask(
            "Q-learning practice",
            config
        ),
        "rl"
    );

});


// ==========================================================
// Legacy and system activity tests
// ==========================================================

test("Legacy keyword fallback remains available", () => {

    assert.equal(
        classifyTask(
            "Mathematics for ML",
            sampleConfig()
        ),
        "math"
    );

});


test("Legacy classifier remains compatible", () => {

    assert.equal(
        classifyLegacyTask("Multi-robot fleet"),
        "fleet"
    );

});


test("Unknown descriptions return other", () => {

    assert.equal(
        classifyTask(
            "Unrecognized activity",
            sampleConfig()
        ),
        "other"
    );

});


test("Sunday rest classification", () => {

    assert.equal(
        classifyTask(
            "Rest / optional revision and catch-up",
            sampleConfig()
        ),
        "rest"
    );

});


test("Saturday weekly review classification", () => {

    assert.equal(
        classifyTask(
            "Weekly review: progress",
            sampleConfig()
        ),
        "review"
    );

});


test("Classification does not modify configuration", () => {

    const config = sampleConfig();

    const original = structuredClone(config);

    classifyTask("Machine Learning", config);

    assert.deepEqual(config, original);

});


// ==========================================================
// Historical progress preservation
// ==========================================================

test("Historical progress survives track renaming", () => {

    const data = sampleData();

    const original = filterData(data, "all", TODAY);

    data.learning.tracks.find(
        t => t.id === "ml"
    ).name = "Applied AI";

    const renamed = filterData(data, "all", TODAY);

    assert.deepEqual(
        original.tracks,
        renamed.tracks
    );

});


test("Historical progress survives track archiving", () => {

    const data = sampleData();

    data.learning.tracks.find(
        t => t.id === "ml"
    ).status = "archived";

    const view = filterData(data, "all", TODAY);

    assert.equal(view.tracks.ml.total, 2);

    assert.equal(view.tracks.ml.completed, 1);

});


test("Historical progress survives track pausing", () => {

    const data = sampleData();

    data.learning.tracks.find(
        t => t.id === "ml"
    ).status = "paused";

    const view = filterData(data, "all", TODAY);

    assert.equal(view.tracks.ml.total, 2);

    assert.equal(view.tracks.ml.completed, 1);

});


// ==========================================================
// Backlog and analytics integration
// ==========================================================

test("Backlog uses permanent track identifier", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(view.backlog.length, 1);

    assert.equal(view.backlog[0].track, "ml");

    assert.equal(
        view.backlog[0].description,
        "Applied AI — 45 min"
    );

});


test("Rest tasks are excluded from backlog", () => {

    const data = sampleData();

    const record = data.progress.daily_records[0];

    record.tasks.push({

        description:
            "Rest / optional revision and catch-up",

        completed: false,

        planned_minutes: null,

        track_id: null
    });

    record.total_tasks++;

    record.pending_tasks++;

    const view = filterData(data, "all", TODAY);

    assert.equal(view.backlog.length, 1);

    assert.equal(view.tracks.rest.total, 1);

});


test("FilterData aggregates permanent identifiers", () => {

    const view = filterData(
        sampleData(), "all", TODAY
    );

    assert.equal(view.tracks.ml.total, 2);

    assert.equal(view.tracks.ml.completed, 1);

    assert.equal(view.summary.completion, 50);

});


test("FilterData uses configured track names", () => {

    const data = sampleData();

    data.progress.daily_records[0].tasks[1] = {

        description: "Vision-based robotics projects",

        completed: false,

        planned_minutes: 45,

        track_id: null
    };

    const view = filterData(data, "all", TODAY);

    assert.equal(view.tracks.vision.total, 1);

    assert.equal(view.backlog[0].track, "vision");

});


test("Legacy records without track IDs remain supported", () => {

    const data = sampleData();

    delete data.progress.daily_records[0]
        .tasks[0].track_id;

    const view = filterData(data, "all", TODAY);

    assert.equal(view.tracks.ml.total, 2);

    assert.equal(view.tracks.ml.completed, 1);

});


// ==========================================================
// Dynamic identifier safety
// ==========================================================

test("Dynamic IDs cannot collide with object properties", () => {

    const data = sampleData();

    data.learning.tracks.push({
        id: "constructor",
        name: "Custom learning activity",
        status: "active",
        minutes: 45
    });

    data.progress.daily_records[0].tasks[1] = {

        description: "Custom learning activity",

        completed: false,

        planned_minutes: 45,

        track_id: "constructor"
    };

    const view = filterData(data, "all", TODAY);

    assert.equal(
        view.tracks.constructor.total,
        1
    );

    assert.equal(
        view.tracks.constructor.completed,
        0
    );

    assert.equal(
        view.backlog[0].track,
        "constructor"
    );

});


test("Unknown explicit IDs are safely aggregated", () => {

    const data = sampleData();

    data.progress.daily_records[0].tasks[1]
        .track_id = "old-track";

    const view = filterData(data, "all", TODAY);

    assert.equal(
        view.tracks["old-track"].total,
        1
    );

    assert.equal(
        view.backlog[0].track,
        "old-track"
    );

});
