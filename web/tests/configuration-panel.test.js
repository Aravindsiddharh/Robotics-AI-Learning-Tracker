import test from "node:test";
import assert from "node:assert/strict";

import {
    renderConfigurationSubmissionControls,
    renderSubmissionInstructions,
    renderConfigurationChangePreview
} from "../js/configuration-panel.js";

import {
    inspectConfigurationChanges
} from "../js/configuration-diff.js";


// ==========================================================
// Test fixtures and helpers
// ==========================================================

function fixture() {

    return {
        start_date: "2026-12-01",
        timezone: "Asia/Kolkata",
        tracks: [
            {
                id: "ml",
                name: "Machine Learning",
                minutes: 60,
                status: "active"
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


function getButton(html, id) {

    const buttons = html.match(
        /<button\b[^>]*>/g
    ) || [];

    const button = buttons.find(
        value => value.includes(`id="${id}"`)
    );

    assert.ok(button, `Missing button: ${id}`);

    return button;
}


function isDisabled(html, id) {

    return /\sdisabled(?:\s|=|>)/.test(
        getButton(html, id)
    );
}


function preview(modify = () => {}) {

    const original = fixture();

    const proposed = structuredClone(original);

    modify(proposed);

    return renderConfigurationChangePreview(
        inspectConfigurationChanges(
            original,
            proposed
        )
    );
}


// ==========================================================
// Submission controls — 8 tests
// ==========================================================

test("Submission section has an accessible heading", () => {

    const html = renderConfigurationSubmissionControls();

    assert.ok(
        html.includes(
            'aria-labelledby="configuration-submission-title"'
        )
    );

    assert.ok(
        html.includes("Configuration submission")
    );
});


test("Download submission control is rendered", () => {

    const html = renderConfigurationSubmissionControls();

    getButton(
        html,
        "download-configuration-submission"
    );
});


test("Copy submission control is rendered", () => {

    const html = renderConfigurationSubmissionControls();

    getButton(
        html,
        "copy-configuration-submission"
    );
});


test("Clean draft disables download", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: false
    });

    assert.equal(
        isDisabled(
            html,
            "download-configuration-submission"
        ),
        true
    );
});


test("Clean draft disables clipboard export", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: false
    });

    assert.equal(
        isDisabled(
            html,
            "copy-configuration-submission"
        ),
        true
    );
});


test("Dirty draft enables download", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true
    });

    assert.equal(
        isDisabled(
            html,
            "download-configuration-submission"
        ),
        false
    );
});


test("Dirty draft enables clipboard export", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true
    });

    assert.equal(
        isDisabled(
            html,
            "copy-configuration-submission"
        ),
        false
    );
});


test("Instructions remain available with a clean draft", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: false
    });

    assert.equal(
        isDisabled(
            html,
            "show-submission-instructions"
        ),
        false
    );
});


// ==========================================================
// Loading and feedback — 6 tests
// ==========================================================

test("Busy state disables both export operations", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true,
        busy: true
    });

    assert.equal(
        isDisabled(
            html,
            "download-configuration-submission"
        ),
        true
    );

    assert.equal(
        isDisabled(
            html,
            "copy-configuration-submission"
        ),
        true
    );
});


test("Busy state renders loading feedback", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true,
        busy: true
    });

    assert.ok(
        html.includes(
            "Preparing verified submission package"
        )
    );
});


test("Idle state does not display loading feedback", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true,
        busy: false
    });

    assert.ok(
        !html.includes(
            "Preparing verified submission package"
        )
    );
});


test("Successful export feedback is rendered", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true,
        message: "Submission exported successfully."
    });

    assert.ok(
        html.includes("Submission exported successfully.")
    );

    assert.ok(html.includes('aria-live="polite"'));
});


test("Export failure feedback is rendered", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true,
        error: "Simulated export failure"
    });

    assert.ok(
        html.includes("Simulated export failure")
    );

    assert.ok(html.includes('role="alert"'));
});


test("Instructions remain available during export", () => {

    const html = renderConfigurationSubmissionControls({
        hasChanges: true,
        busy: true
    });

    assert.equal(
        isDisabled(
            html,
            "show-submission-instructions"
        ),
        false
    );
});


// ==========================================================
// Authenticated instructions — 6 tests
// ==========================================================

test("Submission instructions are initially collapsed", () => {

    const html = renderConfigurationSubmissionControls();

    assert.ok(
        html.includes('aria-expanded="false"')
    );

    assert.match(
        html,
        /id="submission-instructions"\s+hidden/
    );
});


test("Expanded instructions render their contents", () => {

    const html = renderConfigurationSubmissionControls({
        showInstructions: true
    });

    assert.ok(
        html.includes('aria-expanded="true"')
    );

    assert.ok(
        html.includes("Hide submission instructions")
    );

    assert.ok(
        html.includes("Submit configuration securely")
    );

    assert.doesNotMatch(
        html,
        /id="submission-instructions"\s+hidden/
    );
});


test("All eight authenticated submission steps are present", () => {

    const html = renderSubmissionInstructions();

    for (let step = 1; step <= 8; step++) {

        assert.ok(
            html.includes(`Step ${step}`),
            `Missing submission step ${step}`
        );
    }
});


test("Instructions contain repository and authentication commands", () => {

    const html = renderSubmissionInstructions();

    assert.ok(
        html.includes(
            "cd ~/Robotics-AI-Learning-Tracker"
        )
    );

    assert.ok(
        html.includes("gh auth status")
    );
});


test("Instructions contain the read-only submission command", () => {

    const html = renderSubmissionInstructions();

    assert.ok(
        html.includes(
            'python3 scripts/configuration.py submit "$SUBMISSION_FILE"'
        )
    );
});


test("Instructions require receipt-based explicit authorization", () => {

    const html = renderSubmissionInstructions();
    const prepare = 'python3 scripts/configuration.py prepare "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE"';
    const recover = 'python3 scripts/configuration.py recover "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE"';
    const resume = 'python3 scripts/configuration.py resume "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE"';

    assert.ok(html.includes('RECEIPT_FILE="$SUBMISSION_FILE.receipt.json"'));
    assert.ok(html.includes("submission-warning"));
    assert.ok(html.includes(prepare));
    assert.ok(html.includes(recover));
    assert.ok(html.includes(resume + "</pre>"));
    assert.ok(html.includes(resume + " --apply"));
    assert.ok(html.indexOf(prepare) < html.indexOf(recover));
    assert.ok(html.indexOf(recover) < html.indexOf(resume));
    assert.ok(!html.includes('submit "$SUBMISSION_FILE" --apply'));
    assert.ok(html.includes("No automatic merge occurs"));
    assert.ok(html.includes("Safety guarantees"));
});


// ==========================================================
// Structured change preview — 10 tests
// ==========================================================

test("Structured preview renders its heading", () => {

    const html = preview();

    assert.ok(
        html.includes("Configuration change summary")
    );
});


test("Unchanged configuration renders no pending changes", () => {

    const html = preview();

    assert.ok(
        html.includes("No pending configuration changes.")
    );
});


test("Preview displays added modified and unchanged counts", () => {

    const html = preview(config => {
        config.tracks[0].minutes = 90;
    });

    assert.match(
        html,
        /Added<\/span>\s*<strong>0<\/strong>/
    );

    assert.match(
        html,
        /Modified<\/span>\s*<strong>1<\/strong>/
    );

    assert.match(
        html,
        /Unchanged<\/span>\s*<strong>2<\/strong>/
    );
});


test("Preview displays previous and proposed duration", () => {

    const html = preview(config => {
        config.tracks[0].minutes = 90;
    });

    assert.ok(html.includes("Study duration"));
    assert.ok(html.includes("60 minutes"));
    assert.ok(html.includes("90 minutes"));
});


test("Preview displays lifecycle status changes", () => {

    const html = preview(config => {
        config.tracks[0].status = "paused";
    });

    assert.ok(html.includes("Lifecycle status"));
    assert.ok(html.includes("active"));
    assert.ok(html.includes("paused"));
});


test("Preview displays all changed fields", () => {

    const html = preview(config => {
        config.tracks[0].minutes = 90;
        config.tracks[0].status = "paused";
    });

    assert.ok(html.includes("Study duration"));
    assert.ok(html.includes("Lifecycle status"));
});


test("Preview displays newly added learning tracks", () => {

    const html = preview(config => {

        config.tracks.push({
            id: "rl",
            name: "Reinforcement Learning",
            minutes: 45,
            status: "backlog"
        });
    });

    assert.ok(
        html.includes("Reinforcement Learning")
    );

    assert.ok(html.includes("Track ID: rl"));
    assert.ok(html.includes("45 minutes"));
});


test("Removed optional fields display Not configured", () => {

    const html = preview(config => {
        delete config.tracks[1].prerequisite;
    });

    assert.ok(html.includes("Prerequisite"));
    assert.ok(html.includes("Not configured"));
});


test("Scheduled weekday numbers render readable names", () => {

    const html = preview(config => {
        config.tracks[0].weekdays = [0, 2, 4];
    });

    assert.ok(
        html.includes("Monday, Wednesday, Friday")
    );
});


test("Existing track reordering displays an order warning", () => {

    const html = preview(config => {
        config.tracks.reverse();
    });

    assert.ok(
        html.includes("Track order changed")
    );

    assert.ok(
        html.includes("ml → dl → math")
    );

    assert.ok(
        html.includes("math → dl → ml")
    );
});


// ==========================================================
// HTML rendering security — 6 tests
// ==========================================================

test("Success feedback escapes unsafe HTML", () => {

    const html = renderConfigurationSubmissionControls({
        message: "<script>alert(1)</script>"
    });

    assert.ok(!html.includes("<script>"));

    assert.ok(
        html.includes("&lt;script&gt;")
    );
});


test("Error feedback escapes unsafe HTML", () => {

    const html = renderConfigurationSubmissionControls({
        error: '<img src=x onerror="alert(1)">'
    });

    assert.ok(!html.includes("<img"));

    assert.ok(html.includes("&lt;img"));
});


test("Modified track names are safely escaped", () => {

    const html = preview(config => {
        config.tracks[0].name = "<script>Unsafe</script>";
    });

    assert.ok(!html.includes("<script>"));

    assert.ok(
        html.includes("&lt;script&gt;Unsafe")
    );
});


test("Added track names are safely escaped", () => {

    const html = preview(config => {

        config.tracks.push({
            id: "safe_id",
            name: "<img src=x>",
            minutes: 30,
            status: "backlog"
        });
    });

    assert.ok(!html.includes("<img"));
    assert.ok(html.includes("&lt;img"));
});


test("Changed property values are safely escaped", () => {

    const html = preview(config => {

        config.tracks[0].keywords = [
            "<script>unsafe</script>"
        ];
    });

    assert.ok(!html.includes("<script>"));
    assert.ok(html.includes("&lt;script&gt;"));
});


test("Unknown property labels are safely escaped", () => {

    const html = renderConfigurationChangePreview({
        summary: {
            added: 0,
            modified: 1,
            unchanged: 2,
            order_changed: false
        },
        added: [],
        modified: [{
            id: "ml",
            name: "Machine Learning",
            changes: [{
                field: "<script>field</script>",
                operation: "modified",
                before: "old",
                after: "new"
            }]
        }]
    });

    assert.ok(!html.includes("<script>"));

    assert.ok(
        html.includes("&lt;script&gt;field")
    );
});
