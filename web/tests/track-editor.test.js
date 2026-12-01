
import test from "node:test";
import assert from "node:assert/strict";

import {
    summarizeTracks,
    renderTrackCard,
    renderTrackManager,
    createTrackDraft,
    renderTrackForm,
    parseTrackForm
} from "../js/track-editor.js";

import {
    getTrack,
    TrackValidationError
} from "../js/track-manager.js";


// ==========================================================
// Test fixtures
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
            }
        ]
    };
}


function sampleTrack() {

    return {
        id: "rl",
        name: "Reinforcement Learning",
        status: "backlog",
        minutes: 60
    };
}


function sampleForm() {

    const form = new FormData();

    form.set("id", "rl");
    form.set("name", "Reinforcement Learning");
    form.set("minutes", "60");
    form.set("status", "backlog");
    form.set("default_weekdays", "yes");

    return form;
}


// ==========================================================
// Configuration summary tests
// ==========================================================

test("Summary counts all configured tracks", () => {

    const summary = summarizeTracks(
        sampleConfig()
    );

    assert.equal(summary.total, 3);
});


test("Summary counts configured statuses", () => {

    const summary = summarizeTracks(
        sampleConfig()
    );

    assert.equal(summary.active, 2);
    assert.equal(summary.blocked, 1);
    assert.equal(summary.backlog, 0);
    assert.equal(summary.paused, 0);
    assert.equal(summary.completed, 0);
    assert.equal(summary.archived, 0);
});


test("Summary does not modify configuration", () => {

    const config = sampleConfig();
    const original = structuredClone(config);

    summarizeTracks(config);

    assert.deepEqual(config, original);
});


// ==========================================================
// Management page rendering tests
// ==========================================================

test("Management page renders all tracks", () => {

    const html = renderTrackManager(
        sampleConfig(),
        "2026-12-01"
    );

    assert.ok(html.includes("Learning tracks (3)"));
    assert.ok(html.includes("Machine Learning"));
    assert.ok(html.includes("Deep Learning"));
    assert.ok(html.includes("Isaac Sim"));
});


test("Management page filters configured status", () => {

    const html = renderTrackManager(
        sampleConfig(),
        "2026-12-01",
        "blocked"
    );

    assert.ok(html.includes("Learning tracks (1)"));
    assert.ok(html.includes('data-track-id="dl"'));

    assert.ok(
        !html.includes('data-track-id="ml"')
    );
});


test("Management page renders empty filter results", () => {

    const html = renderTrackManager(
        sampleConfig(),
        "2026-12-01",
        "paused"
    );

    assert.ok(
        html.includes("No matching learning tracks.")
    );
});


test("Management page contains Add Track control", () => {

    const html = renderTrackManager(
        sampleConfig(),
        "2026-12-01"
    );

    assert.ok(
        html.includes('id="add-learning-track"')
    );
});


test("Individual track contains Edit Track control", () => {

    const config = sampleConfig();

    const html = renderTrackCard(
        getTrack(config, "ml"),
        config,
        "2026-12-01"
    );

    assert.ok(
        html.includes('data-edit-track="ml"')
    );
});


test("Track card displays scheduling details", () => {

    const config = sampleConfig();

    const html = renderTrackCard(
        getTrack(config, "isaac"),
        config,
        "2026-12-01"
    );

    assert.ok(html.includes("240 min"));
    assert.ok(html.includes("2026-12-01"));
    assert.ok(html.includes("2026-12-13"));
    assert.ok(html.includes("Mon, Tue, Wed, Thu, Fri"));
    assert.ok(html.includes("14:30–18:30 IST"));
});


test("Track card displays prerequisite name", () => {

    const config = sampleConfig();

    const html = renderTrackCard(
        getTrack(config, "dl"),
        config,
        "2026-12-01"
    );

    assert.ok(html.includes("Machine Learning"));
});


test("Track rendering escapes unsafe HTML", () => {

    const config = sampleConfig();

    config.tracks[0].name =
        "<script>alert(1)</script>";

    const html = renderTrackManager(
        config,
        "2026-12-01"
    );

    assert.ok(!html.includes("<script>"));
    assert.ok(html.includes("&lt;script&gt;"));
});


// ==========================================================
// Draft configuration tests
// ==========================================================

test("New draft has no pending changes", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    assert.equal(draft.hasChanges(), false);
});


test("Draft initially matches original configuration", () => {

    const config = sampleConfig();
    const draft = createTrackDraft(config);

    assert.deepEqual(draft.getConfig(), config);
});


test("Draft is independent of source configuration", () => {

    const config = sampleConfig();
    const draft = createTrackDraft(config);

    config.tracks[0].minutes = 999;

    assert.equal(
        getTrack(draft.getConfig(), "ml").minutes,
        60
    );
});


test("Draft accepts duration changes", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.update("ml", {
        minutes: 90
    });

    assert.equal(
        getTrack(draft.getConfig(), "ml").minutes,
        90
    );
});


test("Draft detects pending modifications", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.update("ml", {
        minutes: 90
    });

    assert.equal(draft.hasChanges(), true);
});


test("Draft modifications preserve original configuration", () => {

    const config = sampleConfig();
    const original = structuredClone(config);
    const draft = createTrackDraft(config);

    draft.update("ml", {
        minutes: 90
    });

    assert.deepEqual(config, original);
    assert.deepEqual(draft.getOriginal(), original);
});


test("New track can be added to draft", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.add(sampleTrack());

    assert.equal(
        draft.getConfig().tracks.length,
        4
    );

    assert.equal(
        getTrack(draft.getConfig(), "rl").name,
        "Reinforcement Learning"
    );
});


test("Draft rejects duplicate track ID", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    assert.throws(
        () => draft.add({
            ...sampleTrack(),
            id: "ml"
        }),
        TrackValidationError
    );

    assert.equal(draft.hasChanges(), false);
});


test("Draft rejects reserved track ID", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    assert.throws(
        () => draft.add({
            ...sampleTrack(),
            id: "rest"
        }),
        TrackValidationError
    );

    assert.equal(draft.hasChanges(), false);
});


test("Draft rejects invalid duration without losing changes", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.update("ml", {
        minutes: 90
    });

    const before = draft.getConfig();

    assert.throws(
        () => draft.update("ml", {
            minutes: -1
        }),
        TrackValidationError
    );

    assert.deepEqual(draft.getConfig(), before);
});


test("Draft supports lifecycle status changes", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.setStatus("ml", "paused");

    assert.equal(
        getTrack(draft.getConfig(), "ml").status,
        "paused"
    );
});


test("Draft preserves completed archive history", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.setStatus("ml", "completed");
    draft.setStatus("ml", "archived");

    const track = getTrack(
        draft.getConfig(),
        "ml"
    );

    assert.equal(track.status, "archived");

    assert.equal(
        track.completed_before_archive,
        true
    );
});


test("Draft rejects circular prerequisites", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    assert.throws(
        () => draft.update("ml", {
            prerequisite: "dl"
        }),
        TrackValidationError
    );

    assert.equal(draft.hasChanges(), false);
});


test("Draft getter returns independent copy", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    const copy = draft.getConfig();

    copy.tracks[0].minutes = 999;

    assert.equal(
        getTrack(draft.getConfig(), "ml").minutes,
        60
    );
});


test("Original getter returns independent copy", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    const original = draft.getOriginal();

    original.tracks[0].minutes = 999;

    assert.equal(
        draft.getOriginal().tracks[0].minutes,
        60
    );
});


test("Reset restores original draft configuration", () => {

    const config = sampleConfig();
    const draft = createTrackDraft(config);

    draft.update("ml", {
        minutes: 90
    });

    draft.add(sampleTrack());

    draft.reset();

    assert.deepEqual(draft.getConfig(), config);
    assert.equal(draft.hasChanges(), false);
});


test("Replacing original initializes a fresh draft", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.add(sampleTrack());

    const replacement = sampleConfig();

    replacement.tracks[0].minutes = 120;

    draft.replaceOriginal(replacement);

    assert.deepEqual(
        draft.getConfig(),
        replacement
    );

    assert.deepEqual(
        draft.getOriginal(),
        replacement
    );

    assert.equal(draft.hasChanges(), false);
});


// ==========================================================
// Form rendering tests
// ==========================================================

test("Add Track form renders correctly", () => {

    const html = renderTrackForm(
        sampleConfig()
    );

    assert.ok(html.includes("Add learning track"));

    assert.ok(
        html.includes('id="track-editor-form"')
    );

    assert.ok(
        html.includes("Add track to draft")
    );
});


test("Edit Track form renders existing values", () => {

    const html = renderTrackForm(
        sampleConfig(),
        "ml"
    );

    assert.ok(html.includes("Edit learning track"));

    assert.ok(
        html.includes('value="Machine Learning"')
    );

    assert.ok(html.includes('value="60"'));
});


test("Edit Track form protects permanent ID", () => {

    const html = renderTrackForm(
        sampleConfig(),
        "ml"
    );

    assert.ok(html.includes("readonly required"));
});


test("Form excludes current track as prerequisite", () => {

    const html = renderTrackForm(
        sampleConfig(),
        "ml"
    );

    assert.ok(
        !/<option\s+value="ml"/.test(html)
    );
});


test("Form contains all supported lifecycle statuses", () => {

    const html = renderTrackForm(
        sampleConfig()
    );

    for (const status of [
        "active",
        "blocked",
        "backlog",
        "paused",
        "completed",
        "archived"
    ]) {

        assert.ok(
            html.includes(`value="${status}"`)
        );
    }
});


test("Form contains weekday scheduling controls", () => {

    const html = renderTrackForm(
        sampleConfig(),
        "isaac"
    );

    assert.ok(
        html.includes('name="default_weekdays"')
    );

    for (let day = 0; day <= 6; day++) {

        assert.ok(
            new RegExp(
                `name="weekdays"\\s+value="${day}"`
            ).test(html)
        );
    }
});


test("Form safely escapes existing track names", () => {

    const config = sampleConfig();

    config.tracks[0].name =
        'Robotics "Advanced" <Course>';

    const html = renderTrackForm(
        config,
        "ml"
    );

    assert.ok(
        html.includes(
            "Robotics &quot;Advanced&quot; &lt;Course&gt;"
        )
    );
});


// ==========================================================
// Form conversion tests
// ==========================================================

test("New form converts duration to integer", () => {

    const form = sampleForm();

    const track = parseTrackForm(form);

    assert.equal(track.minutes, 60);
    assert.equal(typeof track.minutes, "number");
});


test("New form includes permanent identifier", () => {

    const track = parseTrackForm(
        sampleForm()
    );

    assert.equal(track.id, "rl");
});


test("Edit form excludes permanent identifier", () => {

    const changes = parseTrackForm(
        sampleForm(),
        true
    );

    assert.equal(
        Object.hasOwn(changes, "id"),
        false
    );
});


test("New form omits empty optional fields", () => {

    const track = parseTrackForm(
        sampleForm()
    );

    for (const field of [
        "start",
        "end",
        "time",
        "prerequisite",
        "weekdays",
        "keywords"
    ]) {

        assert.equal(
            Object.hasOwn(track, field),
            false
        );
    }
});


test("Edit form uses null to remove optional fields", () => {

    const changes = parseTrackForm(
        sampleForm(),
        true
    );

    for (const field of [
        "start",
        "end",
        "time",
        "prerequisite",
        "weekdays",
        "keywords"
    ]) {

        assert.equal(changes[field], null);
    }
});


test("Form converts classification keywords", () => {

    const form = sampleForm();

    form.set(
        "keywords",
        "reinforcement learning, q-learning, policy"
    );

    const track = parseTrackForm(form);

    assert.deepEqual(
        track.keywords,
        [
            "reinforcement learning",
            "q-learning",
            "policy"
        ]
    );
});


test("Form removes blank keyword entries", () => {

    const form = sampleForm();

    form.set(
        "keywords",
        " robotics, , navigation, "
    );

    const track = parseTrackForm(form);

    assert.deepEqual(
        track.keywords,
        ["robotics", "navigation"]
    );
});


test("Form converts custom weekdays to integers", () => {

    const form = sampleForm();

    form.delete("default_weekdays");

    form.append("weekdays", "0");
    form.append("weekdays", "2");
    form.append("weekdays", "4");

    const track = parseTrackForm(form);

    assert.deepEqual(
        track.weekdays,
        [0, 2, 4]
    );
});


test("Default weekdays override custom weekday selections", () => {

    const form = sampleForm();

    form.append("weekdays", "0");
    form.append("weekdays", "2");

    const track = parseTrackForm(form);

    assert.equal(
        Object.hasOwn(track, "weekdays"),
        false
    );
});


test("Parsed form integrates with draft creation", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    const form = sampleForm();

    form.set("prerequisite", "ml");

    draft.add(
        parseTrackForm(form)
    );

    const track = getTrack(
        draft.getConfig(),
        "rl"
    );

    assert.equal(track.prerequisite, "ml");
    assert.equal(track.minutes, 60);
});


test("Invalid parsed form is rejected by draft validation", () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    const form = sampleForm();

    form.set("minutes", "-60");

    assert.throws(
        () => draft.add(
            parseTrackForm(form)
        ),
        TrackValidationError
    );

    assert.equal(draft.hasChanges(), false);
});
