
import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";

import {
    CONFIGURATION_SCHEMA_VERSION,
    CONFIGURATION_TARGET,
    CONFIGURATION_FILENAME,
    SUBMISSION_FILENAME,
    ConfigurationExportError,
    canonicalStringify,
    serializeConfiguration,
    sha256,
    configurationFingerprint,
    validateConfigurationTransition,
    createSubmissionPackage,
    createDraftSubmission,
    validateSubmissionPackage,
    verifySubmissionIntegrity,
    verifySubmissionAgainstBase,
    serializeSubmissionPackage,
    downloadJSON,
    copyJSON,
    downloadConfiguration,
    copyConfiguration,
    downloadSubmissionPackage,
    copySubmissionPackage
} from "../js/configuration.js";

import {
    createTrackDraft
} from "../js/track-editor.js";


// ==========================================================
// Independent configuration fixtures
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
                id: "robotics",
                name: "Robotics — Coursera",
                status: "active",
                minutes: 45
            }
        ]
    };
}


function modifiedConfig(original = sampleConfig()) {

    const config = structuredClone(original);

    config.tracks.find(
        track => track.id === "ml"
    ).minutes = 90;

    return config;
}


async function sampleSubmission() {

    const original = sampleConfig();

    const proposed = modifiedConfig(original);

    return createSubmissionPackage(
        original,
        proposed,
        webcrypto
    );
}


// ==========================================================
// Simulated browser environment
// ==========================================================

function createEnvironment() {

    const state = {
        blob: null,
        anchor: null,
        appended: false,
        clicked: false,
        removed: false,
        revoked: false,
        clipboardText: null,
        timers: []
    };

    const environment = {

        Blob,

        URL: {

            createObjectURL(blob) {

                state.blob = blob;

                return "blob:test-configuration";
            },

            revokeObjectURL(url) {

                assert.equal(
                    url,
                    "blob:test-configuration"
                );

                state.revoked = true;
            }
        },

        document: {

            createElement(tag) {

                assert.equal(tag, "a");

                const anchor = {

                    href: "",
                    download: "",
                    style: {},

                    click() {
                        state.clicked = true;
                    },

                    remove() {
                        state.removed = true;
                    }
                };

                state.anchor = anchor;

                return anchor;
            },

            body: {

                appendChild(anchor) {

                    assert.equal(
                        anchor,
                        state.anchor
                    );

                    state.appended = true;
                }
            }
        },

        navigator: {

            clipboard: {

                async writeText(text) {

                    state.clipboardText = text;
                }
            }
        },

        setTimeout(callback, delay) {

            state.timers.push({
                callback,
                delay
            });
        }
    };

    return {
        environment,
        state
    };
}


// ==========================================================
// SECTION A — Serialization and fingerprinting
// 15 tests
// ==========================================================

test("Canonical serialization sorts object properties", () => {

    assert.equal(
        canonicalStringify({
            b: 2,
            a: 1
        }),
        '{"a":1,"b":2}'
    );
});


test("Canonical serialization sorts nested properties", () => {

    assert.equal(
        canonicalStringify({
            z: {
                b: 2,
                a: 1
            },
            a: true
        }),
        '{"a":true,"z":{"a":1,"b":2}}'
    );
});


test("Canonical serialization preserves array order", () => {

    assert.equal(
        canonicalStringify([3, 1, 2]),
        "[3,1,2]"
    );

    assert.notEqual(
        canonicalStringify([1, 2]),
        canonicalStringify([2, 1])
    );
});


test("Canonical serialization preserves Unicode", () => {

    assert.equal(
        canonicalStringify("Robotics — Coursera"),
        '"Robotics — Coursera"'
    );

    assert.equal(
        canonicalStringify("தமிழ்"),
        '"தமிழ்"'
    );

    assert.equal(
        canonicalStringify("🤖"),
        '"🤖"'
    );
});


test("Configuration serialization supports JSON round-trip", () => {

    const config = sampleConfig();

    const text = serializeConfiguration(config);

    assert.deepEqual(
        JSON.parse(text),
        config
    );

    assert.ok(text.endsWith("\n"));
});


test("SHA-256 matches known reference digest", async () => {

    assert.equal(
        await sha256("abc", webcrypto),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
});


test("Configuration fingerprint has valid hexadecimal format", async () => {

    const fingerprint =
        await configurationFingerprint(
            sampleConfig(),
            webcrypto
        );

    assert.match(
        fingerprint,
        /^[a-f0-9]{64}$/
    );
});


test("Identical configurations have identical fingerprints", async () => {

    const config = sampleConfig();

    assert.equal(

        await configurationFingerprint(
            config,
            webcrypto
        ),

        await configurationFingerprint(
            structuredClone(config),
            webcrypto
        )
    );
});


test("Fingerprint is independent of object property ordering", async () => {

    const config = sampleConfig();

    const reordered = Object.fromEntries(
        Object.entries(config).reverse()
    );

    assert.equal(

        await configurationFingerprint(
            config,
            webcrypto
        ),

        await configurationFingerprint(
            reordered,
            webcrypto
        )
    );
});


test("Configuration modification changes fingerprint", async () => {

    const original = sampleConfig();

    const proposed = modifiedConfig(original);

    assert.notEqual(

        await configurationFingerprint(
            original,
            webcrypto
        ),

        await configurationFingerprint(
            proposed,
            webcrypto
        )
    );
});


test("Fingerprint generation preserves original configuration", async () => {

    const config = sampleConfig();

    const snapshot = structuredClone(config);

    await configurationFingerprint(
        config,
        webcrypto
    );

    assert.deepEqual(config, snapshot);
});


test("Canonical serialization rejects unsupported numbers", () => {

    for (const value of [
        NaN,
        Infinity,
        -Infinity,
        1.5,
        Number.MAX_SAFE_INTEGER + 1
    ]) {

        assert.throws(
            () => canonicalStringify(value),
            ConfigurationExportError
        );
    }
});


test("Canonical serialization rejects circular references", () => {

    const circular = {};

    circular.self = circular;

    assert.throws(
        () => canonicalStringify(circular),
        ConfigurationExportError
    );
});


test("Canonical serialization rejects unsupported JSON values", () => {

    for (const value of [
        undefined,
        new Date(),
        new Map(),
        new Set(),
        Symbol("test"),
        10n,
        () => {}
    ]) {

        assert.throws(
            () => canonicalStringify(value),
            ConfigurationExportError
        );
    }
});


test("Canonical serialization rejects invalid Unicode", () => {

    for (const value of [
        "\uD800",
        "\uDC00",
        "\uD800A"
    ]) {

        assert.throws(
            () => canonicalStringify(value),
            ConfigurationExportError
        );
    }
});


// ==========================================================
// SECTION B — Submission package validation
// 20 tests
// ==========================================================

test("Valid configuration transition is accepted", () => {

    const original = sampleConfig();

    assert.equal(

        validateConfigurationTransition(
            original,
            modifiedConfig(original)
        ),

        true
    );
});


test("Submission package contains required metadata", async () => {

    const submission = await sampleSubmission();

    assert.equal(
        submission.schema_version,
        CONFIGURATION_SCHEMA_VERSION
    );

    assert.equal(
        submission.target,
        CONFIGURATION_TARGET
    );

    assert.equal(
        submission.configuration.tracks.length,
        3
    );
});


test("Submission contains correct base fingerprint", async () => {

    const original = sampleConfig();

    const submission = await sampleSubmission();

    assert.equal(

        submission.base_fingerprint,

        await configurationFingerprint(
            original,
            webcrypto
        )
    );
});


test("Submission contains correct proposed fingerprint", async () => {

    const submission = await sampleSubmission();

    assert.equal(

        submission.proposed_fingerprint,

        await configurationFingerprint(
            modifiedConfig(),
            webcrypto
        )
    );
});


test("Submission integrates with track draft manager", async () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.update("ml", {
        minutes: 90
    });

    assert.deepEqual(

        await createDraftSubmission(
            draft,
            webcrypto
        ),

        await sampleSubmission()
    );
});


test("Valid submission package passes structural validation", async () => {

    const submission = await sampleSubmission();

    assert.deepEqual(
        validateSubmissionPackage(submission),
        submission
    );
});


test("Valid submission passes integrity verification", async () => {

    assert.equal(

        await verifySubmissionIntegrity(
            await sampleSubmission(),
            webcrypto
        ),

        true
    );
});


test("Submission verifies against original configuration", async () => {

    assert.equal(

        await verifySubmissionAgainstBase(
            await sampleSubmission(),
            sampleConfig(),
            webcrypto
        ),

        true
    );
});


test("Unchanged configuration submission is rejected", async () => {

    const original = sampleConfig();

    await assert.rejects(

        () => createSubmissionPackage(
            original,
            structuredClone(original),
            webcrypto
        ),

        /No configuration changes/
    );
});


test("Removing an existing permanent track ID is rejected", async () => {

    const original = sampleConfig();

    const proposed = modifiedConfig(original);

    proposed.tracks = proposed.tracks.filter(
        track => track.id !== "robotics"
    );

    await assert.rejects(

        () => createSubmissionPackage(
            original,
            proposed,
            webcrypto
        ),

        /Permanent track ID/
    );
});


test("Global learning start date is protected", async () => {

    const original = sampleConfig();

    const proposed = modifiedConfig(original);

    proposed.start_date = "2027-01-01";

    await assert.rejects(

        () => createSubmissionPackage(
            original,
            proposed,
            webcrypto
        ),

        /start date/
    );
});


test("Global learning timezone is protected", async () => {

    const original = sampleConfig();

    const proposed = modifiedConfig(original);

    proposed.timezone = "Australia/Brisbane";

    await assert.rejects(

        () => createSubmissionPackage(
            original,
            proposed,
            webcrypto
        ),

        /timezone/
    );
});


test("Unsupported submission schema is rejected", async () => {

    const submission = await sampleSubmission();

    submission.schema_version = 99;

    assert.throws(

        () => validateSubmissionPackage(
            submission
        ),

        /schema version/
    );
});


test("Incorrect submission target is rejected", async () => {

    const submission = await sampleSubmission();

    submission.target = "README.md";

    assert.throws(

        () => validateSubmissionPackage(
            submission
        ),

        /target/
    );
});


test("Invalid submission fingerprint is rejected", async () => {

    const submission = await sampleSubmission();

    submission.base_fingerprint = "invalid";

    assert.throws(

        () => validateSubmissionPackage(
            submission
        ),

        /fingerprint/
    );
});


test("Changed submission contents fail integrity verification", async () => {

    const submission = await sampleSubmission();

    submission.configuration.tracks[0].minutes = 999;

    await assert.rejects(

        () => verifySubmissionIntegrity(
            submission,
            webcrypto
        ),

        /fingerprint mismatch/
    );
});


test("Stale base configuration causes a conflict", async () => {

    const submission = await sampleSubmission();

    const newerConfig = sampleConfig();

    newerConfig.tracks[0].minutes = 120;

    await assert.rejects(

        () => verifySubmissionAgainstBase(
            submission,
            newerConfig,
            webcrypto
        ),

        /Configuration conflict/
    );
});


test("Submission serialization supports JSON round-trip", async () => {

    const submission = await sampleSubmission();

    const text = await serializeSubmissionPackage(
        submission,
        true,
        webcrypto
    );

    assert.deepEqual(
        JSON.parse(text),
        submission
    );
});


test("New learning tracks can be included in submissions", async () => {

    const draft = createTrackDraft(
        sampleConfig()
    );

    draft.add({

        id: "rl",
        name: "Reinforcement Learning",
        status: "backlog",
        minutes: 60,
        prerequisite: "ml"
    });

    const submission = await createDraftSubmission(
        draft,
        webcrypto
    );

    assert.equal(
        submission.configuration.tracks.length,
        4
    );

    assert.ok(

        submission.configuration.tracks.some(
            track => track.id === "rl"
        )
    );
});


test("Submission creation preserves original configuration", async () => {

    const original = sampleConfig();

    const snapshot = structuredClone(original);

    await createSubmissionPackage(
        original,
        modifiedConfig(original),
        webcrypto
    );

    assert.deepEqual(original, snapshot);
});


// ==========================================================
// SECTION C — Download and clipboard utilities
// 17 tests
// ==========================================================

test("Valid JSON download is initiated", () => {

    const { environment, state } =
        createEnvironment();

    assert.equal(

        downloadJSON(
            '{"example":true}',
            "example.json",
            environment
        ),

        true
    );

    assert.equal(state.clicked, true);
});


test("Configuration download uses correct filename", () => {

    const { environment, state } =
        createEnvironment();

    downloadConfiguration(
        sampleConfig(),
        environment
    );

    assert.equal(
        state.anchor.download,
        CONFIGURATION_FILENAME
    );

    assert.equal(
        CONFIGURATION_FILENAME,
        "learning.json"
    );
});


test("Configuration download contains correct JSON", async () => {

    const { environment, state } =
        createEnvironment();

    const config = modifiedConfig();

    downloadConfiguration(
        config,
        environment
    );

    assert.deepEqual(

        JSON.parse(await state.blob.text()),

        config
    );
});


test("Configuration download has correct MIME type", () => {

    const { environment, state } =
        createEnvironment();

    downloadConfiguration(
        sampleConfig(),
        environment
    );

    assert.equal(
        state.blob.type,
        "application/json;charset=utf-8"
    );
});


test("Temporary download element is removed", () => {

    const { environment, state } =
        createEnvironment();

    downloadConfiguration(
        sampleConfig(),
        environment
    );

    assert.equal(state.appended, true);
    assert.equal(state.removed, true);
});


test("Temporary download URL is released", () => {

    const { environment, state } =
        createEnvironment();

    downloadConfiguration(
        sampleConfig(),
        environment
    );

    assert.equal(state.revoked, false);

    assert.equal(state.timers.length, 1);

    state.timers[0].callback();

    assert.equal(state.revoked, true);
});


test("Invalid JSON downloads are rejected", () => {

    const { environment } =
        createEnvironment();

    assert.throws(

        () => downloadJSON(
            "invalid JSON",
            "learning.json",
            environment
        ),

        /valid JSON/
    );
});


test("Unsafe JSON filenames are rejected", () => {

    const { environment } =
        createEnvironment();

    for (const filename of [
        "../learning.json",
        "/tmp/learning.json",
        "learning.txt",
        "learning.json\n"
    ]) {

        assert.throws(

            () => downloadJSON(
                "{}",
                filename,
                environment
            ),

            /filename/
        );
    }
});


test("Missing browser download APIs are handled", () => {

    assert.throws(

        () => downloadJSON(
            "{}",
            "learning.json",
            {}
        ),

        /unavailable/
    );
});


test("Learning configuration is copied to clipboard", async () => {

    const { environment, state } =
        createEnvironment();

    const config = modifiedConfig();

    assert.equal(

        await copyConfiguration(
            config,
            environment
        ),

        true
    );

    assert.deepEqual(

        JSON.parse(state.clipboardText),

        config
    );
});


test("Missing clipboard API is handled", async () => {

    await assert.rejects(

        () => copyJSON("{}", {}),

        /unavailable/
    );
});


test("Clipboard permission failure is handled", async () => {

    const { environment } =
        createEnvironment();

    environment.navigator.clipboard.writeText =
        async () => {

            throw new Error(
                "Permission denied"
            );
        };

    await assert.rejects(

        () => copyConfiguration(
            sampleConfig(),
            environment
        ),

        /Permission denied/
    );
});


test("Verified submission package can be downloaded", async () => {

    const { environment, state } =
        createEnvironment();

    const submission = await sampleSubmission();

    await downloadSubmissionPackage(
        submission,
        environment,
        webcrypto
    );

    assert.equal(
        state.anchor.download,
        SUBMISSION_FILENAME
    );

    assert.deepEqual(

        JSON.parse(await state.blob.text()),

        submission
    );
});


test("Verified submission package can be copied", async () => {

    const { environment, state } =
        createEnvironment();

    const submission = await sampleSubmission();

    await copySubmissionPackage(
        submission,
        environment,
        webcrypto
    );

    assert.deepEqual(

        JSON.parse(state.clipboardText),

        submission
    );
});


test("Invalid submission cannot be downloaded or copied", async () => {

    const { environment, state } =
        createEnvironment();

    const submission = await sampleSubmission();

    submission.configuration.tracks[0].minutes = 999;

    await assert.rejects(

        () => downloadSubmissionPackage(
            submission,
            environment,
            webcrypto
        ),

        /fingerprint mismatch/
    );

    assert.equal(state.clicked, false);

    await assert.rejects(

        () => copySubmissionPackage(
            submission,
            environment,
            webcrypto
        ),

        /fingerprint mismatch/
    );

    assert.equal(state.clipboardText, null);
});


test("Invalid clipboard JSON is rejected", async () => {

    const { environment } =
        createEnvironment();

    await assert.rejects(

        () => copyJSON(
            "invalid JSON",
            environment
        ),

        /valid JSON/
    );
});


test("Export operations preserve original configuration", async () => {

    const { environment } =
        createEnvironment();

    const config = sampleConfig();

    const snapshot = structuredClone(config);

    downloadConfiguration(
        config,
        environment
    );

    await copyConfiguration(
        config,
        environment
    );

    const submission = await createSubmissionPackage(
        config,
        modifiedConfig(config),
        webcrypto
    );

    await downloadSubmissionPackage(
        submission,
        environment,
        webcrypto
    );

    await copySubmissionPackage(
        submission,
        environment,
        webcrypto
    );

    assert.deepEqual(config, snapshot);
});
