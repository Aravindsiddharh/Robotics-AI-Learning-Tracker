
import test from "node:test";
import assert from "node:assert/strict";

import {
    validateTrack,
    validateConfig,
    addTrack,
    TrackValidationError
} from "../js/track-manager.js";


function sampleTrack() {

    return {
        id: "ml",
        name: "Machine Learning",
        status: "active",
        minutes: 60
    };
}


function sampleConfig() {

    return {
        start_date: "2026-12-01",
        timezone: "Asia/Kolkata",
        tracks: [sampleTrack()]
    };
}


test("Reserved rest identifier is rejected", () => {

    assert.throws(
        () => validateTrack({
            ...sampleTrack(),
            id: "rest"
        }),
        /Reserved track ID/
    );

});


test("Reserved review identifier is rejected", () => {

    assert.throws(
        () => validateTrack({
            ...sampleTrack(),
            id: "review"
        }),
        /Reserved track ID/
    );

});


test("Reserved other identifier is rejected", () => {

    assert.throws(
        () => validateTrack({
            ...sampleTrack(),
            id: "other"
        }),
        /Reserved track ID/
    );

});


test("Reserved identifiers are rejected during creation", () => {

    for (const id of ["rest", "review", "other"]) {

        assert.throws(

            () => addTrack(
                sampleConfig(),
                {
                    ...sampleTrack(),
                    id
                }
            ),

            TrackValidationError
        );
    }

});


test("Similar non-reserved identifiers remain valid", () => {

    for (const id of [
        "rest-day",
        "weekly-review",
        "other_subject",
        "review2"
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


test("Configuration rejects reserved identifiers", () => {

    const config = sampleConfig();

    config.tracks[0].id = "rest";

    assert.throws(
        () => validateConfig(config),
        TrackValidationError
    );

});


test("Existing valid configuration is unaffected", () => {

    const config = sampleConfig();

    assert.deepEqual(
        validateConfig(config),
        config
    );

});
