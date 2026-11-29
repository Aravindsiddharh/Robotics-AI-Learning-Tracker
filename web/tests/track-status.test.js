
import test from "node:test";
import assert from "node:assert/strict";

import {
    isTrackCompleted,
    trackStatus
} from "../js/data.js";


// ==========================================================
// Independent test configuration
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
                minutes: 60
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
                weekdays: [0, 1, 2, 3, 4]
            }
        ]
    };
}


function activeTrack() {

    return {
        id: "robotics",
        name: "Robotics",
        status: "active",
        minutes: 45
    };
}


function status(
    track = activeTrack(),
    today = "2026-12-01",
    config = sampleConfig()
) {

    return trackStatus(
        track,
        today,
        config
    );
}


// ==========================================================
// Date boundary tests
// ==========================================================

test("Before global learning start", () => {

    assert.equal(
        status(activeTrack(), "2026-11-29"),
        "scheduled"
    );

});


test("On global learning start", () => {

    assert.equal(status(), "active");

});


test("Before individual track start", () => {

    const track = {
        ...activeTrack(),
        start: "2026-12-10"
    };

    assert.equal(status(track), "scheduled");

});


test("On individual track start", () => {

    const track = {
        ...activeTrack(),
        start: "2026-12-10"
    };

    assert.equal(
        status(track, "2026-12-10"),
        "active"
    );

});


test("Global learning start takes precedence", () => {

    const track = {
        ...activeTrack(),
        start: "2026-11-01"
    };

    assert.equal(
        status(track, "2026-11-29"),
        "scheduled"
    );

});


test("After individual track end", () => {

    const config = sampleConfig();

    assert.equal(
        status(
            config.tracks[2],
            "2026-12-14",
            config
        ),
        "schedule ended"
    );

});


test("Final scheduled day remains active", () => {

    const config = sampleConfig();

    assert.equal(
        status(
            config.tracks[2],
            "2026-12-13",
            config
        ),
        "active"
    );

});


// ==========================================================
// Explicit lifecycle statuses
// ==========================================================

test("Paused status takes precedence", () => {

    const track = {
        ...activeTrack(),
        status: "paused",
        prerequisite: "ml"
    };

    assert.equal(status(track), "paused");

});


test("Archived status takes precedence", () => {

    const track = {
        ...activeTrack(),
        status: "archived",
        prerequisite: "ml"
    };

    assert.equal(status(track), "archived");

});


test("Completed status takes precedence", () => {

    const track = {
        ...activeTrack(),
        status: "completed"
    };

    assert.equal(
        status(track, "2026-11-29"),
        "completed"
    );

});


test("Explicit blocked status is preserved", () => {

    const track = {
        ...activeTrack(),
        status: "blocked"
    };

    assert.equal(status(track), "blocked");

});


test("Explicit backlog status is preserved", () => {

    const track = {
        ...activeTrack(),
        status: "backlog"
    };

    assert.equal(status(track), "backlog");

});


// ==========================================================
// Prerequisite completion
// ==========================================================

test("Incomplete prerequisite blocks active track", () => {

    const track = {
        ...activeTrack(),
        prerequisite: "ml"
    };

    assert.equal(status(track), "blocked");

});


test("Missing prerequisite blocks active track", () => {

    const track = {
        ...activeTrack(),
        prerequisite: "unknown"
    };

    assert.equal(status(track), "blocked");

});


test("Completed prerequisite allows active track", () => {

    const config = sampleConfig();

    config.tracks[0].status = "completed";

    const track = {
        ...activeTrack(),
        prerequisite: "ml"
    };

    assert.equal(
        status(track, "2026-12-01", config),
        "active"
    );

});


test("Archived completed prerequisite is accepted", () => {

    const config = sampleConfig();

    Object.assign(config.tracks[0], {
        status: "archived",
        completed_before_archive: true
    });

    const track = {
        ...activeTrack(),
        prerequisite: "ml"
    };

    assert.equal(
        status(track, "2026-12-01", config),
        "active"
    );

});


test("Archived unfinished prerequisite remains blocked", () => {

    const config = sampleConfig();

    Object.assign(config.tracks[0], {
        status: "archived",
        completed_before_archive: false
    });

    const track = {
        ...activeTrack(),
        prerequisite: "ml"
    };

    assert.equal(
        status(track, "2026-12-01", config),
        "blocked"
    );

});


test("Archived prerequisite without completion flag is blocked", () => {

    const config = sampleConfig();

    config.tracks[0].status = "archived";

    const track = {
        ...activeTrack(),
        prerequisite: "ml"
    };

    assert.equal(
        status(track, "2026-12-01", config),
        "blocked"
    );

});


test("Completed prerequisite does not automatically activate track", () => {

    const config = sampleConfig();

    config.tracks[0].status = "completed";

    assert.equal(
        status(
            config.tracks[1],
            "2026-12-01",
            config
        ),
        "blocked"
    );

});


// ==========================================================
// Completion helper tests
// ==========================================================

test("Completed track is recognized", () => {

    assert.equal(
        isTrackCompleted({
            status: "completed"
        }),
        true
    );

});


test("Archived completion history is recognized", () => {

    assert.equal(
        isTrackCompleted({
            status: "archived",
            completed_before_archive: true
        }),
        true
    );

});


test("Archived unfinished track is not completed", () => {

    assert.equal(
        isTrackCompleted({
            status: "archived",
            completed_before_archive: false
        }),
        false
    );

});


test("Missing prerequisite is not completed", () => {

    assert.equal(
        isTrackCompleted(undefined),
        false
    );

});


test("Completion flag requires actual boolean true", () => {

    assert.equal(
        isTrackCompleted({
            status: "archived",
            completed_before_archive: "true"
        }),
        false
    );

});


// ==========================================================
// Lifecycle and scheduling separation
// ==========================================================

test("Sunday does not change lifecycle status", () => {

    assert.equal(
        status(activeTrack(), "2026-12-06"),
        "active"
    );

});


test("Weekday restrictions do not change lifecycle status", () => {

    const config = sampleConfig();

    assert.equal(
        status(
            config.tracks[2],
            "2026-12-05",
            config
        ),
        "active"
    );

});


test("Status evaluation does not modify configuration", () => {

    const config = sampleConfig();

    const original = structuredClone(config);

    status(
        config.tracks[1],
        "2026-12-01",
        config
    );

    assert.deepEqual(config, original);

});


test("Missing configured status defaults to backlog", () => {

    const track = activeTrack();

    delete track.status;

    assert.equal(status(track), "backlog");

});
