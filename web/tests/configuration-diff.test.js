import test from "node:test";
import assert from "node:assert/strict";

import {
    inspectTrackChanges,
    inspectConfigurationChanges,
    inspectDraftChanges
} from "../js/configuration-diff.js";

import {
    createTrackDraft
} from "../js/track-editor.js";


function fixture() {

    return {
        start_date: "2026-12-01",
        timezone: "Asia/Kolkata",
        tracks: [
            {
                id: "ml",
                name: "Machine Learning",
                minutes: 60,
                status: "active",
                keywords: ["regression", "classification"]
            },
            {
                id: "dl",
                name: "Deep Learning",
                minutes: 60,
                status: "blocked",
                prerequisite: "ml"
            },
            {
                id: "math",
                name: "Mathematics",
                minutes: 30,
                status: "active"
            }
        ]
    };
}


function compare(modify) {

    const original = fixture();
    const proposed = structuredClone(original);

    modify(proposed);

    return inspectConfigurationChanges(
        original,
        proposed
    );
}


// ==========================================================
// Basic comparison
// ==========================================================

test("Unchanged configuration has no differences", () => {

    const result = compare(() => {});

    assert.equal(result.summary.added, 0);
    assert.equal(result.summary.modified, 0);
    assert.equal(result.summary.unchanged, 3);
    assert.equal(result.summary.changed_fields, 0);
    assert.equal(result.summary.order_changed, false);
});


test("Track duration changes are detected", () => {

    const result = compare(config => {
        config.tracks[0].minutes = 90;
    });

    assert.deepEqual(
        result.modified[0].changes,
        [{
            field: "minutes",
            operation: "modified",
            before: 60,
            after: 90
        }]
    );
});


test("Track name changes preserve permanent ID", () => {

    const result = compare(config => {
        config.tracks[0].name = "Applied Machine Learning";
    });

    assert.equal(result.modified[0].id, "ml");

    assert.equal(
        result.modified[0].name,
        "Applied Machine Learning"
    );

    assert.equal(
        result.modified[0].changes[0].field,
        "name"
    );
});


test("Lifecycle status changes are detected", () => {

    const result = compare(config => {
        config.tracks[0].status = "paused";
    });

    assert.deepEqual(
        result.modified[0].changes[0],
        {
            field: "status",
            operation: "modified",
            before: "active",
            after: "paused"
        }
    );
});


test("Multiple fields in one track are detected", () => {

    const result = compare(config => {
        config.tracks[0].minutes = 90;
        config.tracks[0].status = "paused";
    });

    assert.equal(result.summary.modified, 1);
    assert.equal(result.summary.changed_fields, 2);
});


test("Multiple modified tracks are counted", () => {

    const result = compare(config => {
        config.tracks[0].minutes = 90;
        config.tracks[2].minutes = 45;
    });

    assert.equal(result.summary.modified, 2);
    assert.equal(result.summary.unchanged, 1);
});


test("Unchanged track identifiers are preserved", () => {

    const result = compare(config => {
        config.tracks[0].minutes = 90;
    });

    assert.deepEqual(
        result.unchanged,
        ["dl", "math"]
    );
});


// ==========================================================
// Added tracks and optional fields
// ==========================================================

test("New learning track is detected", () => {

    const result = compare(config => {

        config.tracks.push({
            id: "rl",
            name: "Reinforcement Learning",
            minutes: 45,
            status: "backlog"
        });
    });

    assert.equal(result.summary.added, 1);
    assert.equal(result.summary.modified, 0);
    assert.equal(result.summary.proposed_tracks, 4);
    assert.equal(result.added[0].id, "rl");
});


test("Added tracks do not increase modified field count", () => {

    const result = compare(config => {

        config.tracks.push({
            id: "cv",
            name: "Computer Vision",
            minutes: 60,
            status: "backlog"
        });
    });

    assert.equal(result.summary.changed_fields, 0);
});


test("Added optional field is detected", () => {

    const result = compare(config => {
        config.tracks[2].weekdays = [0, 2, 4];
    });

    assert.deepEqual(
        result.modified[0].changes[0],
        {
            field: "weekdays",
            operation: "added",
            before: null,
            after: [0, 2, 4]
        }
    );
});


test("Removed prerequisite is detected", () => {

    const result = compare(config => {
        delete config.tracks[1].prerequisite;
    });

    assert.deepEqual(
        result.modified[0].changes[0],
        {
            field: "prerequisite",
            operation: "removed",
            before: "ml",
            after: null
        }
    );
});


test("Removed classification keywords are detected", () => {

    const result = compare(config => {
        delete config.tracks[0].keywords;
    });

    assert.equal(
        result.modified[0].changes[0].operation,
        "removed"
    );

    assert.deepEqual(
        result.modified[0].changes[0].before,
        ["regression", "classification"]
    );
});


test("Array value changes are detected", () => {

    const result = compare(config => {
        config.tracks[0].keywords.push("clustering");
    });

    assert.equal(
        result.modified[0].changes[0].operation,
        "modified"
    );

    assert.deepEqual(
        result.modified[0].changes[0].after,
        ["regression", "classification", "clustering"]
    );
});


test("Equivalent arrays are not reported as changed", () => {

    const result = compare(config => {

        config.tracks[0].keywords = [
            "regression",
            "classification"
        ];
    });

    assert.equal(result.summary.modified, 0);
});


// ==========================================================
// Ordering and canonical comparison
// ==========================================================

test("Object property ordering does not create differences", () => {

    const result = compare(config => {

        config.tracks[2] = {
            status: "active",
            minutes: 30,
            name: "Mathematics",
            id: "math"
        };
    });

    assert.equal(result.summary.modified, 0);
});


test("Existing track reordering is detected", () => {

    const result = compare(config => {
        config.tracks.reverse();
    });

    assert.equal(result.summary.order_changed, true);

    assert.equal(result.summary.modified, 0);

    assert.deepEqual(
        result.ordering.before,
        ["ml", "dl", "math"]
    );

    assert.deepEqual(
        result.ordering.after,
        ["math", "dl", "ml"]
    );
});


test("Appending a track is not existing track reordering", () => {

    const result = compare(config => {

        config.tracks.push({
            id: "cv",
            name: "Computer Vision",
            minutes: 60,
            status: "backlog"
        });
    });

    assert.equal(result.summary.order_changed, false);
});


test("Inserting a track preserves existing relative order", () => {

    const result = compare(config => {

        config.tracks.splice(1, 0, {
            id: "cv",
            name: "Computer Vision",
            minutes: 60,
            status: "backlog"
        });
    });

    assert.equal(result.summary.added, 1);
    assert.equal(result.summary.order_changed, false);
});


// ==========================================================
// Validation protections
// ==========================================================

test("Removing an existing permanent track is rejected", () => {

    assert.throws(() => {

        compare(config => {
            config.tracks.pop();
        });
    });
});


test("Changing the global start date is rejected", () => {

    assert.throws(() => {

        compare(config => {
            config.start_date = "2027-01-01";
        });
    });
});


test("Changing the global timezone is rejected", () => {

    assert.throws(() => {

        compare(config => {
            config.timezone = "UTC";
        });
    });
});


test("Invalid track duration is rejected", () => {

    assert.throws(() => {

        compare(config => {
            config.tracks[0].minutes = -10;
        });
    });
});


test("Duplicate track identifiers are rejected", () => {

    assert.throws(() => {

        compare(config => {
            config.tracks.push(
                structuredClone(config.tracks[0])
            );
        });
    });
});


test("Circular prerequisites are rejected", () => {

    assert.throws(() => {

        compare(config => {
            config.tracks[0].prerequisite = "dl";
        });
    });
});


// ==========================================================
// Data preservation
// ==========================================================

test("Comparison does not mutate input configurations", () => {

    const original = fixture();
    const proposed = structuredClone(original);

    proposed.tracks[0].minutes = 90;

    const originalSnapshot = structuredClone(original);
    const proposedSnapshot = structuredClone(proposed);

    inspectConfigurationChanges(original, proposed);

    assert.deepEqual(original, originalSnapshot);
    assert.deepEqual(proposed, proposedSnapshot);
});


test("Added track results are independent copies", () => {

    const original = fixture();
    const proposed = structuredClone(original);

    proposed.tracks.push({
        id: "cv",
        name: "Computer Vision",
        minutes: 60,
        status: "backlog"
    });

    const result = inspectConfigurationChanges(
        original,
        proposed
    );

    result.added[0].minutes = 999;

    assert.equal(proposed.tracks[3].minutes, 60);
});


test("Changed field values are independent copies", () => {

    const original = fixture();
    const proposed = structuredClone(original);

    proposed.tracks[0].keywords.push("clustering");

    const result = inspectConfigurationChanges(
        original,
        proposed
    );

    result.modified[0].changes[0].after.push("test");

    assert.equal(proposed.tracks[0].keywords.length, 3);
});


// ==========================================================
// Draft integration
// ==========================================================

test("Draft comparison detects pending changes", () => {

    const draft = createTrackDraft(fixture());

    draft.update("ml", {
        minutes: 90
    });

    const result = inspectDraftChanges(draft);

    assert.equal(result.summary.modified, 1);
    assert.equal(result.modified[0].id, "ml");
});


test("Draft comparison preserves unsaved changes", () => {

    const draft = createTrackDraft(fixture());

    draft.update("ml", {
        minutes: 90
    });

    inspectDraftChanges(draft);

    assert.equal(draft.hasChanges(), true);

    assert.equal(
        draft.getOriginal().tracks[0].minutes,
        60
    );

    assert.equal(
        draft.getConfig().tracks[0].minutes,
        90
    );
});


test("Reset draft produces no differences", () => {

    const draft = createTrackDraft(fixture());

    draft.update("ml", {
        minutes: 90
    });

    draft.reset();

    const result = inspectDraftChanges(draft);

    assert.equal(result.summary.modified, 0);
    assert.equal(result.summary.added, 0);
});


test("Invalid draft objects are rejected", () => {

    assert.throws(() => inspectDraftChanges(null));

    assert.throws(() => inspectDraftChanges({}));
});


test("Direct track comparison excludes permanent ID field", () => {

    const changes = inspectTrackChanges(
        {
            id: "ml",
            minutes: 60
        },
        {
            id: "ml",
            minutes: 90
        }
    );

    assert.equal(changes.length, 1);
    assert.equal(changes[0].field, "minutes");
});


test("Changed fields are returned in deterministic order", () => {

    const result = compare(config => {
        config.tracks[0].status = "paused";
        config.tracks[0].name = "Applied ML";
        config.tracks[0].minutes = 90;
    });

    assert.deepEqual(
        result.modified[0].changes.map(
            change => change.field
        ),
        ["minutes", "name", "status"]
    );
});
