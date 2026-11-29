
import test from "node:test";
import assert from "node:assert/strict";

import {
    VALID_STATUSES,
    TrackValidationError,
    validateDate,
    validateTrack,
    validateConfig,
    validateTimezone,
    listTracks,
    getTrack,
    addTrack,
    updateTrack,
    setTrackStatus
} from "../js/track-manager.js";


// ==========================================================
// Independent test fixtures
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
                id: "dl",
                name: "Deep Learning",
                status: "blocked",
                minutes: 60,
                prerequisite: "ml"
            },
            {
                id: "isaac",
                name: "Isaac Sim",
                status: "active",
                minutes: 240,
                start: "2026-12-01",
                end: "2026-12-13",
                weekdays: [0, 1, 2, 3, 4],
                time: "14:30–18:30 IST"
            },
            {
                id: "cv",
                name: "Computer Vision",
                status: "backlog",
                minutes: 45
            }
        ]
    };
}


function sampleTrack() {

    return {
        id: "rl",
        name: "Reinforcement Learning",
        status: "backlog",
        minutes: 60,
        keywords: [
            "reinforcement learning",
            "q-learning"
        ]
    };
}


function rejectsTrack(changes) {

    assert.throws(

        () => validateTrack({
            ...sampleTrack(),
            ...changes
        }),

        TrackValidationError
    );
}


function rejectsConfig(modify) {

    const config = sampleConfig();

    modify(config);

    assert.throws(
        () => validateConfig(config),
        TrackValidationError
    );
}


// ==========================================================
// Date validation tests
// ==========================================================

test("Valid ISO date is accepted", () => {

    assert.equal(
        validateDate("2026-12-01"),
        "2026-12-01"
    );

});


test("Valid leap year date is accepted", () => {

    assert.equal(
        validateDate("2028-02-29"),
        "2028-02-29"
    );

});


test("Invalid calendar dates are rejected", () => {

    for (const value of [
        "2026-02-30",
        "2026-02-29",
        "2026-13-01",
        "2026-00-01",
        "2026-01-00"
    ]) {

        assert.throws(
            () => validateDate(value),
            TrackValidationError
        );
    }

});


test("Non-standard date formats are rejected", () => {

    for (const value of [
        "2026-2-01",
        "01-12-2026",
        "20261201",
        "2026-12-01T00:00:00Z",
        "0000-01-01"
    ]) {

        assert.throws(
            () => validateDate(value),
            TrackValidationError
        );
    }

});


test("Non-string dates are rejected", () => {

    for (const value of [
        null,
        20261201,
        true,
        {}
    ]) {

        assert.throws(
            () => validateDate(value),
            TrackValidationError
        );
    }

});


// ==========================================================
// Individual track validation tests
// ==========================================================

test("Valid track is accepted", () => {

    const track = sampleTrack();

    assert.deepEqual(
        validateTrack(track),
        track
    );

});


test("Track must be an object", () => {

    for (const value of [
        null,
        [],
        "track",
        1
    ]) {

        assert.throws(
            () => validateTrack(value),
            TrackValidationError
        );
    }

});


test("Required track fields cannot be omitted", () => {

    for (const field of [
        "id",
        "name",
        "status",
        "minutes"
    ]) {

        const track = sampleTrack();

        delete track[field];

        assert.throws(
            () => validateTrack(track),
            TrackValidationError
        );
    }

});


test("Invalid identifiers are rejected", () => {

    for (const id of [
        "",
        "RL",
        "reinforcement learning",
        "1rl",
        "-rl",
        "rl.test",
        "rl\n"
    ]) {

        rejectsTrack({ id });
    }

});


test("Valid identifiers are accepted", () => {

    for (const id of [
        "rl",
        "rl-advanced",
        "rl_v2",
        "robot2"
    ]) {

        assert.equal(
            validateTrack({
                ...sampleTrack(),
                id
            }).id,
            id
        );
    }

});


test("Invalid names are rejected", () => {

    for (const name of [
        "",
        "   ",
        "First\nSecond",
        "First\rSecond",
        null,
        100
    ]) {

        rejectsTrack({ name });
    }

});


test("All supported lifecycle statuses are accepted", () => {

    for (const status of VALID_STATUSES) {

        assert.equal(
            validateTrack({
                ...sampleTrack(),
                status
            }).status,
            status
        );
    }

});


test("Unsupported statuses are rejected", () => {

    for (const status of [
        "running",
        "scheduled",
        "schedule ended",
        "",
        null
    ]) {

        rejectsTrack({ status });
    }

});


test("Invalid study durations are rejected", () => {

    for (const minutes of [
        0,
        -1,
        30.5,
        true,
        "60",
        null,
        Infinity,
        NaN,
        Number.MAX_SAFE_INTEGER + 1
    ]) {

        rejectsTrack({ minutes });
    }

});


test("Positive integer duration is accepted", () => {

    assert.equal(
        validateTrack({
            ...sampleTrack(),
            minutes: 90
        }).minutes,
        90
    );

});


test("Invalid optional start date is rejected", () => {

    rejectsTrack({
        start: "2026-02-30"
    });

});


test("Invalid optional end date is rejected", () => {

    rejectsTrack({
        end: "2026-13-01"
    });

});


test("Reversed date range is rejected", () => {

    rejectsTrack({
        start: "2026-12-20",
        end: "2026-12-10"
    });

});


test("Same-day date range is accepted", () => {

    const track = {
        ...sampleTrack(),
        start: "2026-12-10",
        end: "2026-12-10"
    };

    assert.deepEqual(
        validateTrack(track),
        track
    );

});


test("Valid weekday restrictions are accepted", () => {

    assert.deepEqual(
        validateTrack({
            ...sampleTrack(),
            weekdays: [0, 2, 4, 6]
        }).weekdays,
        [0, 2, 4, 6]
    );

});


test("Invalid weekday values are rejected", () => {

    for (const weekdays of [
        [],
        [7],
        [-1],
        [1.5],
        [true],
        ["1"],
        null,
        "Monday"
    ]) {

        rejectsTrack({ weekdays });
    }

});


test("Duplicate weekdays are rejected", () => {

    rejectsTrack({
        weekdays: [0, 1, 1]
    });

});


test("Invalid fixed time labels are rejected", () => {

    for (const time of [
        "",
        "   ",
        "14:30\n18:30",
        1430,
        null
    ]) {

        rejectsTrack({ time });
    }

});


test("Valid fixed time label is accepted", () => {

    assert.equal(
        validateTrack({
            ...sampleTrack(),
            time: "14:30–18:30 IST"
        }).time,
        "14:30–18:30 IST"
    );

});


test("Invalid prerequisite identifiers are rejected", () => {

    for (const prerequisite of [
        "",
        "Machine Learning",
        "ML",
        null
    ]) {

        rejectsTrack({ prerequisite });
    }

});


test("Self-dependency is rejected", () => {

    rejectsTrack({
        prerequisite: "rl"
    });

});


test("Invalid classification keywords are rejected", () => {

    for (const keywords of [
        [],
        [""],
        ["   "],
        [123],
        ["robotics", null],
        null,
        "robotics"
    ]) {

        rejectsTrack({ keywords });
    }

});


test("Normalized duplicate keywords are rejected", () => {

    rejectsTrack({
        keywords: [
            "Robotics",
            " robotics "
        ]
    });

});


test("Distinct classification keywords are accepted", () => {

    const keywords = [
        "Reinforcement Learning",
        "Q-learning"
    ];

    assert.deepEqual(
        validateTrack({
            ...sampleTrack(),
            keywords
        }).keywords,
        keywords
    );

});


test("Archive history must be a boolean", () => {

    rejectsTrack({
        status: "archived",
        completed_before_archive: "true"
    });

});


test("Archive history is rejected on non-archived tracks", () => {

    rejectsTrack({
        status: "active",
        completed_before_archive: true
    });

});


test("Archived completion history is accepted", () => {

    const track = {
        ...sampleTrack(),
        status: "archived",
        completed_before_archive: true
    };

    assert.deepEqual(
        validateTrack(track),
        track
    );

});


// ==========================================================
// Complete configuration validation
// ==========================================================

test("Valid configuration is accepted", () => {

    const config = sampleConfig();

    assert.deepEqual(
        validateConfig(config),
        config
    );

});


test("Configuration must be an object", () => {

    for (const value of [
        null,
        [],
        "config"
    ]) {

        assert.throws(
            () => validateConfig(value),
            TrackValidationError
        );
    }

});


test("Required configuration fields cannot be omitted", () => {

    for (const field of [
        "start_date",
        "timezone",
        "tracks"
    ]) {

        rejectsConfig(config => {

            delete config[field];

        });
    }

});


test("Invalid global start date is rejected", () => {

    rejectsConfig(config => {

        config.start_date = "2026-02-30";

    });

});


test("Valid named timezone is accepted", () => {

    assert.equal(
        validateTimezone("Asia/Kolkata"),
        "Asia/Kolkata"
    );

});


test("Invalid timezone is rejected", () => {

    rejectsConfig(config => {

        config.timezone = "Invalid/Timezone";

    });

});


test("Tracks must be an array", () => {

    rejectsConfig(config => {

        config.tracks = {};

    });

});


test("Duplicate track identifiers are rejected", () => {

    rejectsConfig(config => {

        config.tracks.push(
            structuredClone(config.tracks[0])
        );

    });

});


test("Unknown prerequisite is rejected", () => {

    rejectsConfig(config => {

        config.tracks[0].prerequisite =
            "unknown";

    });

});


test("Circular prerequisites are rejected", () => {

    rejectsConfig(config => {

        config.tracks[0].prerequisite = "dl";

    });

});


test("Multi-track circular dependencies are rejected", () => {

    rejectsConfig(config => {

        config.tracks[0].prerequisite = "cv";
        config.tracks[3].prerequisite = "dl";

    });

});


test("Validation does not modify original configuration", () => {

    const config = sampleConfig();

    const original = structuredClone(config);

    validateConfig(config);

    assert.deepEqual(config, original);

});


// ==========================================================
// Track retrieval
// ==========================================================

test("List all tracks", () => {

    assert.equal(
        listTracks(sampleConfig()).length,
        4
    );

});


test("Filter tracks by lifecycle status", () => {

    const config = sampleConfig();

    assert.equal(
        listTracks(config, "active").length,
        2
    );

    assert.equal(
        listTracks(config, "blocked").length,
        1
    );

    assert.equal(
        listTracks(config, "backlog").length,
        1
    );

});


test("Invalid status filter is rejected", () => {

    assert.throws(
        () => listTracks(sampleConfig(), "running"),
        TrackValidationError
    );

});


test("Retrieved tracks are independent copies", () => {

    const config = sampleConfig();

    const tracks = listTracks(config);

    tracks[0].minutes = 999;

    tracks[0].keywords.push("modified");

    assert.equal(config.tracks[0].minutes, 60);

    assert.equal(
        config.tracks[0].keywords.includes("modified"),
        false
    );

});


test("Retrieve track by permanent ID", () => {

    assert.equal(
        getTrack(sampleConfig(), "ml").name,
        "Machine Learning"
    );

});


test("Individual track retrieval returns an independent copy", () => {

    const config = sampleConfig();

    const track = getTrack(config, "ml");

    track.minutes = 999;

    assert.equal(
        getTrack(config, "ml").minutes,
        60
    );

});


test("Unknown track retrieval is rejected", () => {

    assert.throws(
        () => getTrack(sampleConfig(), "unknown"),
        TrackValidationError
    );

});


// ==========================================================
// Track creation
// ==========================================================

test("Create new learning track", () => {

    const config = sampleConfig();

    const updated = addTrack(
        config,
        sampleTrack()
    );

    assert.equal(updated.tracks.length, 5);

    assert.equal(
        getTrack(updated, "rl").name,
        "Reinforcement Learning"
    );

    assert.equal(config.tracks.length, 4);

});


test("New track is independently copied", () => {

    const track = sampleTrack();

    const updated = addTrack(
        sampleConfig(),
        track
    );

    track.minutes = 999;

    track.keywords.push("modified");

    const stored = getTrack(updated, "rl");

    assert.equal(stored.minutes, 60);

    assert.equal(
        stored.keywords.includes("modified"),
        false
    );

});


test("Duplicate track creation is rejected", () => {

    const config = sampleConfig();

    assert.throws(
        () => addTrack(
            config,
            getTrack(config, "ml")
        ),
        TrackValidationError
    );

});


test("New track with unknown prerequisite is rejected", () => {

    assert.throws(

        () => addTrack(sampleConfig(), {
            ...sampleTrack(),
            prerequisite: "unknown"
        }),

        TrackValidationError
    );

});


// ==========================================================
// Track modification
// ==========================================================

test("Update study duration", () => {

    const config = sampleConfig();

    const updated = updateTrack(
        config,
        "ml",
        { minutes: 90 }
    );

    assert.equal(
        getTrack(updated, "ml").minutes,
        90
    );

    assert.equal(
        getTrack(config, "ml").minutes,
        60
    );

});


test("Rename track while preserving ID", () => {

    const updated = updateTrack(
        sampleConfig(),
        "ml",
        { name: "Applied Machine Learning" }
    );

    const track = getTrack(updated, "ml");

    assert.equal(track.id, "ml");

    assert.equal(
        track.name,
        "Applied Machine Learning"
    );

});


test("Track identifier cannot be modified", () => {

    assert.throws(

        () => updateTrack(
            sampleConfig(),
            "ml",
            { id: "new-ml" }
        ),

        TrackValidationError
    );

});


test("Unsupported editable fields are rejected", () => {

    assert.throws(

        () => updateTrack(
            sampleConfig(),
            "ml",
            { unsupported: true }
        ),

        TrackValidationError
    );

});


test("Unknown track modification is rejected", () => {

    assert.throws(

        () => updateTrack(
            sampleConfig(),
            "unknown",
            { minutes: 90 }
        ),

        TrackValidationError
    );

});


test("Invalid changes object is rejected", () => {

    assert.throws(

        () => updateTrack(
            sampleConfig(),
            "ml",
            null
        ),

        TrackValidationError
    );

});


test("Invalid duration update preserves original", () => {

    const config = sampleConfig();

    const original = structuredClone(config);

    assert.throws(

        () => updateTrack(
            config,
            "ml",
            { minutes: -1 }
        ),

        TrackValidationError
    );

    assert.deepEqual(config, original);

});


test("Remove optional scheduling fields", () => {

    const updated = updateTrack(
        sampleConfig(),
        "isaac",
        {
            start: null,
            end: null,
            weekdays: null,
            time: null
        }
    );

    const track = getTrack(updated, "isaac");

    for (const field of [
        "start",
        "end",
        "weekdays",
        "time"
    ]) {

        assert.equal(
            Object.hasOwn(track, field),
            false
        );

    }

});


test("Remove optional prerequisite", () => {

    const updated = updateTrack(
        sampleConfig(),
        "dl",
        { prerequisite: null }
    );

    assert.equal(

        Object.hasOwn(
            getTrack(updated, "dl"),
            "prerequisite"
        ),

        false
    );

});


test("Remove optional keywords", () => {

    const updated = updateTrack(
        sampleConfig(),
        "ml",
        { keywords: null }
    );

    assert.equal(

        Object.hasOwn(
            getTrack(updated, "ml"),
            "keywords"
        ),

        false
    );

});


test("Circular prerequisite update is rejected", () => {

    assert.throws(

        () => updateTrack(
            sampleConfig(),
            "ml",
            { prerequisite: "dl" }
        ),

        TrackValidationError
    );

});


test("Updated values are independently copied", () => {

    const changes = {
        keywords: ["new keyword"]
    };

    const updated = updateTrack(
        sampleConfig(),
        "ml",
        changes
    );

    changes.keywords.push("modified");

    assert.deepEqual(
        getTrack(updated, "ml").keywords,
        ["new keyword"]
    );

});


// ==========================================================
// Lifecycle management
// ==========================================================

test("Pause learning track", () => {

    const updated = setTrackStatus(
        sampleConfig(),
        "ml",
        "paused"
    );

    assert.equal(
        getTrack(updated, "ml").status,
        "paused"
    );

});


test("Resume paused learning track", () => {

    const paused = setTrackStatus(
        sampleConfig(),
        "ml",
        "paused"
    );

    const resumed = setTrackStatus(
        paused,
        "ml",
        "active"
    );

    assert.equal(
        getTrack(resumed, "ml").status,
        "active"
    );

});


test("Activate backlog learning track", () => {

    const updated = setTrackStatus(
        sampleConfig(),
        "cv",
        "active"
    );

    assert.equal(
        getTrack(updated, "cv").status,
        "active"
    );

});


test("Complete learning track", () => {

    const updated = setTrackStatus(
        sampleConfig(),
        "ml",
        "completed"
    );

    assert.equal(
        getTrack(updated, "ml").status,
        "completed"
    );

});


test("Archive completed track preserves completion", () => {

    const completed = setTrackStatus(
        sampleConfig(),
        "ml",
        "completed"
    );

    const archived = setTrackStatus(
        completed,
        "ml",
        "archived"
    );

    assert.equal(
        getTrack(archived, "ml")
            .completed_before_archive,
        true
    );

});


test("Repeated archive preserves completion", () => {

    const completed = setTrackStatus(
        sampleConfig(),
        "ml",
        "completed"
    );

    const archived = setTrackStatus(
        completed,
        "ml",
        "archived"
    );

    const repeated = setTrackStatus(
        archived,
        "ml",
        "archived"
    );

    assert.equal(
        getTrack(repeated, "ml")
            .completed_before_archive,
        true
    );

});


test("Archive unfinished track does not create completion history", () => {

    const archived = setTrackStatus(
        sampleConfig(),
        "ml",
        "archived"
    );

    assert.equal(

        Object.hasOwn(
            getTrack(archived, "ml"),
            "completed_before_archive"
        ),

        false
    );

});


test("Reactivation clears archive completion flag", () => {

    const completed = setTrackStatus(
        sampleConfig(),
        "ml",
        "completed"
    );

    const archived = setTrackStatus(
        completed,
        "ml",
        "archived"
    );

    const reactivated = setTrackStatus(
        archived,
        "ml",
        "active"
    );

    assert.equal(

        Object.hasOwn(
            getTrack(reactivated, "ml"),
            "completed_before_archive"
        ),

        false
    );

});


test("Completing prerequisite does not automatically activate dependent", () => {

    const updated = setTrackStatus(
        sampleConfig(),
        "ml",
        "completed"
    );

    assert.equal(
        getTrack(updated, "dl").status,
        "blocked"
    );

});


test("Invalid lifecycle status is rejected", () => {

    assert.throws(

        () => setTrackStatus(
            sampleConfig(),
            "ml",
            "running"
        ),

        TrackValidationError
    );

});


test("Management operations preserve original configuration", () => {

    const original = sampleConfig();

    const snapshot = structuredClone(original);

    let updated = addTrack(
        original,
        sampleTrack()
    );

    updated = updateTrack(
        updated,
        "rl",
        { minutes: 90 }
    );

    updated = setTrackStatus(
        updated,
        "rl",
        "active"
    );

    updated = setTrackStatus(
        updated,
        "ml",
        "completed"
    );

    updated = setTrackStatus(
        updated,
        "ml",
        "archived"
    );

    validateConfig(updated);

    assert.deepEqual(
        original,
        snapshot
    );

    assert.equal(
        updated.tracks.length,
        5
    );

});
