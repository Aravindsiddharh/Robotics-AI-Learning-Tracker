
/**
 * Learning configuration serialization and fingerprinting.
 *
 * Provides deterministic JSON serialization for detecting
 * configuration changes and preventing stale submissions.
 *
 * This module does not perform repository writes.
 */

import {
    validateConfig
} from "./track-manager.js";


// ==========================================================
// Configuration constants
// ==========================================================

export const CONFIGURATION_SCHEMA_VERSION = 1;

export const CONFIGURATION_TARGET =
    "config/learning.json";


// ==========================================================
// Configuration export error
// ==========================================================

export class ConfigurationExportError extends Error {

    constructor(message) {

        super(message);

        this.name = "ConfigurationExportError";
    }
}


// ==========================================================
// Unicode validation
// ==========================================================

function validateUnicode(value) {

    for (let index = 0; index < value.length; index++) {

        const code = value.charCodeAt(index);

        // High surrogate must have a matching low surrogate.

        if (code >= 0xD800 && code <= 0xDBFF) {

            const next = value.charCodeAt(index + 1);

            if (!(next >= 0xDC00 && next <= 0xDFFF)) {

                throw new ConfigurationExportError(
                    "Invalid Unicode surrogate pair"
                );
            }

            index++;

        } else if (code >= 0xDC00 && code <= 0xDFFF) {

            throw new ConfigurationExportError(
                "Unexpected Unicode low surrogate"
            );
        }
    }
}


// ==========================================================
// Deterministic JSON serialization
// ==========================================================

function serializeValue(value, ancestors) {

    if (value === null) {

        return "null";
    }

    if (typeof value === "string") {

        validateUnicode(value);

        return JSON.stringify(value);
    }

    if (typeof value === "boolean") {

        return JSON.stringify(value);
    }

    if (typeof value === "number") {

        // Restrict numbers to safe integers to ensure
        // consistent JavaScript and Python serialization.

        if (!Number.isSafeInteger(value)) {

            throw new ConfigurationExportError(
                "Configuration numbers must be safe integers"
            );
        }

        return JSON.stringify(value);
    }

    if (typeof value !== "object") {

        throw new ConfigurationExportError(
            `Unsupported JSON value: ${typeof value}`
        );
    }

    if (ancestors.has(value)) {

        throw new ConfigurationExportError(
            "Circular JSON references are not supported"
        );
    }

    ancestors.add(value);

    try {

        // Preserve the order of arrays.

        if (Array.isArray(value)) {

            const items = [];

            for (
                let index = 0;
                index < value.length;
                index++
            ) {

                if (!Object.hasOwn(value, index)) {

                    throw new ConfigurationExportError(
                        "Sparse arrays are not supported"
                    );
                }

                items.push(
                    serializeValue(
                        value[index],
                        ancestors
                    )
                );
            }

            return `[${items.join(",")}]`;
        }

        // Accept plain JSON objects only.

        const prototype = Object.getPrototypeOf(value);

        if (
            prototype !== Object.prototype &&
            prototype !== null
        ) {

            throw new ConfigurationExportError(
                "Only plain JSON objects are supported"
            );
        }

        // Sort object keys using UTF-16 ordering.
        // Python must reproduce the same ordering.

        const keys = Object.keys(value).sort();

        const properties = keys.map(key => {

            validateUnicode(key);

            const serializedKey = JSON.stringify(key);

            const serializedValue = serializeValue(
                value[key],
                ancestors
            );

            return `${serializedKey}:${serializedValue}`;
        });

        return `{${properties.join(",")}}`;

    } finally {

        ancestors.delete(value);
    }
}


// ==========================================================
// Public canonical serialization
// ==========================================================

export function canonicalStringify(value) {

    return serializeValue(
        value,
        new Set()
    );
}


// ==========================================================
// Configuration JSON serialization
// ==========================================================

export function serializeConfiguration(
    config,
    pretty = true
) {

    validateConfig(config);

    // Validate the complete JSON structure, including
    // optional or additional configuration fields.

    const canonical = canonicalStringify(config);

    if (!pretty) {

        return canonical;
    }

    return JSON.stringify(
        config,
        null,
        2
    ) + "\n";
}


// ==========================================================
// SHA-256 hashing
// ==========================================================

export async function sha256(
    text,
    cryptoProvider = globalThis.crypto
) {

    if (typeof text !== "string") {

        throw new ConfigurationExportError(
            "SHA-256 input must be a string"
        );
    }

    validateUnicode(text);

    if (!cryptoProvider?.subtle?.digest) {

        throw new ConfigurationExportError(
            "Web Crypto API is unavailable"
        );
    }

    const bytes = new TextEncoder().encode(text);

    const digest = await cryptoProvider.subtle.digest(
        "SHA-256",
        bytes
    );

    return Array.from(
        new Uint8Array(digest),

        byte => byte
            .toString(16)
            .padStart(2, "0")

    ).join("");
}


// ==========================================================
// Learning configuration fingerprint
// ==========================================================

export async function configurationFingerprint(
    config,
    cryptoProvider = globalThis.crypto
) {

    const serialized = serializeConfiguration(
        config,
        false
    );

    return sha256(
        serialized,
        cryptoProvider
    );
}


// ==========================================================
// Submission package constants
// ==========================================================

export const SUBMISSION_FILENAME =
    "learning-configuration-submission.json";

const FINGERPRINT_PATTERN = /^[a-f0-9]{64}$/;

const SUBMISSION_FIELDS = new Set([
    "schema_version",
    "target",
    "base_fingerprint",
    "proposed_fingerprint",
    "configuration"
]);


// ==========================================================
// Submission validation helpers
// ==========================================================

function isPlainObject(value) {

    return (

        value !== null &&

        typeof value === "object" &&

        !Array.isArray(value) &&

        (
            Object.getPrototypeOf(value) ===
                Object.prototype ||

            Object.getPrototypeOf(value) === null
        )
    );
}


function validateFingerprint(value, field) {

    if (
        typeof value !== "string" ||
        value.length !== 64 ||
        !FINGERPRINT_PATTERN.test(value)
    ) {

        throw new ConfigurationExportError(
            `${field} must be a valid SHA-256 fingerprint`
        );
    }

    return value;
}


// ==========================================================
// Validate configuration transition
// ==========================================================

export function validateConfigurationTransition(
    original,
    proposed
) {

    validateConfig(original);

    validateConfig(proposed);

    // Validate the complete supported JSON structure.

    canonicalStringify(original);

    canonicalStringify(proposed);


    // Global scheduling settings cannot be modified
    // through the track management interface.

    if (
        original.start_date !== proposed.start_date
    ) {

        throw new ConfigurationExportError(
            "Global learning start date cannot be modified"
        );
    }

    if (
        original.timezone !== proposed.timezone
    ) {

        throw new ConfigurationExportError(
            "Global learning timezone cannot be modified"
        );
    }


    // Preserve all existing permanent track identifiers.

    const proposedIds = new Set(

        proposed.tracks.map(track => track.id)
    );

    for (const track of original.tracks) {

        if (!proposedIds.has(track.id)) {

            throw new ConfigurationExportError(

                `Permanent track ID cannot be removed: ${track.id}`
            );
        }
    }


    // Prevent changes to unrelated global configuration
    // fields outside the tracks array.

    const {
        tracks: originalTracks,
        ...originalSettings
    } = original;

    const {
        tracks: proposedTracks,
        ...proposedSettings
    } = proposed;

    if (

        canonicalStringify(originalSettings) !==

        canonicalStringify(proposedSettings)

    ) {

        throw new ConfigurationExportError(

            "Global configuration fields cannot be modified"
        );
    }

    return true;
}


// ==========================================================
// Create a configuration submission package
// ==========================================================

export async function createSubmissionPackage(
    original,
    proposed,
    cryptoProvider = globalThis.crypto
) {

    // Capture independent JSON snapshots before
    // beginning asynchronous fingerprint calculation.

    const originalSnapshot = JSON.parse(

        serializeConfiguration(original, false)
    );

    const proposedSnapshot = JSON.parse(

        serializeConfiguration(proposed, false)
    );


    // Validate permitted configuration changes.

    validateConfigurationTransition(

        originalSnapshot,

        proposedSnapshot
    );


    // Calculate both deterministic fingerprints.

    const [

        baseFingerprint,

        proposedFingerprint

    ] = await Promise.all([

        configurationFingerprint(
            originalSnapshot,
            cryptoProvider
        ),

        configurationFingerprint(
            proposedSnapshot,
            cryptoProvider
        )
    ]);


    // Reject submissions without meaningful changes.

    if (baseFingerprint === proposedFingerprint) {

        throw new ConfigurationExportError(

            "No configuration changes to submit"
        );
    }


    return {

        schema_version:
            CONFIGURATION_SCHEMA_VERSION,

        target:
            CONFIGURATION_TARGET,

        base_fingerprint:
            baseFingerprint,

        proposed_fingerprint:
            proposedFingerprint,

        configuration:
            proposedSnapshot
    };
}


// ==========================================================
// Create submission directly from a track draft
// ==========================================================

export async function createDraftSubmission(
    draft,
    cryptoProvider = globalThis.crypto
) {

    if (

        !draft ||

        typeof draft.getOriginal !== "function" ||

        typeof draft.getConfig !== "function"

    ) {

        throw new ConfigurationExportError(

            "Invalid configuration draft"
        );
    }


    return createSubmissionPackage(

        draft.getOriginal(),

        draft.getConfig(),

        cryptoProvider
    );
}


// ==========================================================
// Validate submission package structure
// ==========================================================

export function validateSubmissionPackage(
    submission
) {

    if (!isPlainObject(submission)) {

        throw new ConfigurationExportError(

            "Submission package must be an object"
        );
    }


    // Reject missing fields.

    for (const field of SUBMISSION_FIELDS) {

        if (!Object.hasOwn(submission, field)) {

            throw new ConfigurationExportError(

                `Missing submission field: ${field}`
            );
        }
    }


    // Reject unexpected fields.

    for (const field of Object.keys(submission)) {

        if (!SUBMISSION_FIELDS.has(field)) {

            throw new ConfigurationExportError(

                `Unsupported submission field: ${field}`
            );
        }
    }


    // Validate the supported submission schema.

    if (

        submission.schema_version !==
            CONFIGURATION_SCHEMA_VERSION

    ) {

        throw new ConfigurationExportError(

            "Unsupported submission schema version"
        );
    }


    // Restrict the intended repository destination.

    if (

        submission.target !== CONFIGURATION_TARGET

    ) {

        throw new ConfigurationExportError(

            "Invalid configuration submission target"
        );
    }


    validateFingerprint(

        submission.base_fingerprint,

        "base_fingerprint"
    );

    validateFingerprint(

        submission.proposed_fingerprint,

        "proposed_fingerprint"
    );


    // Reject submissions claiming no changes.

    if (

        submission.base_fingerprint ===

        submission.proposed_fingerprint

    ) {

        throw new ConfigurationExportError(

            "Submission contains no configuration changes"
        );
    }


    // Validate proposed configuration.

    validateConfig(submission.configuration);

    canonicalStringify(submission);

    return submission;
}


// ==========================================================
// Verify proposed configuration integrity
// ==========================================================

export async function verifySubmissionIntegrity(
    submission,
    cryptoProvider = globalThis.crypto
) {

    validateSubmissionPackage(submission);

    const snapshot = JSON.parse(

        canonicalStringify(submission)
    );


    const actualFingerprint =
        await configurationFingerprint(

            snapshot.configuration,

            cryptoProvider
        );


    if (

        actualFingerprint !==

        snapshot.proposed_fingerprint

    ) {

        throw new ConfigurationExportError(

            "Proposed configuration fingerprint mismatch"
        );
    }

    return true;
}


// ==========================================================
// Verify submission against current configuration
// ==========================================================

export async function verifySubmissionAgainstBase(
    submission,
    currentConfig,
    cryptoProvider = globalThis.crypto
) {

    validateSubmissionPackage(submission);

    const submissionSnapshot = JSON.parse(

        canonicalStringify(submission)
    );

    const currentSnapshot = JSON.parse(

        serializeConfiguration(
            currentConfig,
            false
        )
    );


    await verifySubmissionIntegrity(

        submissionSnapshot,

        cryptoProvider
    );


    const currentFingerprint =
        await configurationFingerprint(

            currentSnapshot,

            cryptoProvider
        );


    if (

        currentFingerprint !==

        submissionSnapshot.base_fingerprint

    ) {

        throw new ConfigurationExportError(

            "Configuration conflict: the original configuration has changed"
        );
    }


    validateConfigurationTransition(

        currentSnapshot,

        submissionSnapshot.configuration
    );

    return true;
}


// ==========================================================
// Serialize submission package for export
// ==========================================================

export async function serializeSubmissionPackage(
    submission,
    pretty = true,
    cryptoProvider = globalThis.crypto
) {

    validateSubmissionPackage(submission);

    const snapshot = JSON.parse(

        canonicalStringify(submission)
    );


    await verifySubmissionIntegrity(

        snapshot,

        cryptoProvider
    );


    if (!pretty) {

        return canonicalStringify(snapshot);
    }


    return JSON.stringify(

        snapshot,

        null,

        2

    ) + "\n";
}


// ==========================================================
// Configuration export filenames
// ==========================================================

export const CONFIGURATION_FILENAME = "learning.json";


// ==========================================================
// Download JSON text
// ==========================================================

export function downloadJSON(
    text,
    filename,
    environment = globalThis
) {

    if (
        typeof text !== "string" ||
        text.trim().length === 0
    ) {

        throw new ConfigurationExportError(
            "Download content must be a non-empty string"
        );
    }


    // Accept valid JSON content only.

    try {

        JSON.parse(text);

    } catch (error) {

        throw new ConfigurationExportError(
            "Download content must contain valid JSON"
        );
    }


    // Prevent invalid or unsafe filenames.

    if (
        typeof filename !== "string" ||
        !/^[a-zA-Z0-9_-]+\.json$/.test(filename) ||
        /[\r\n]/.test(filename)
    ) {

        throw new ConfigurationExportError(
            "Invalid JSON download filename"
        );
    }


    const {
        document,
        URL,
        Blob,
        setTimeout
    } = environment;


    // Verify required browser capabilities.

    if (
        !document?.createElement ||
        !document?.body?.appendChild ||
        typeof Blob !== "function" ||
        !URL?.createObjectURL ||
        !URL?.revokeObjectURL ||
        typeof setTimeout !== "function"
    ) {

        throw new ConfigurationExportError(
            "Browser download API is unavailable"
        );
    }


    let objectURL = null;

    let anchor = null;


    try {

        // Create a temporary JSON file in browser memory.

        const blob = new Blob(
            [text],
            {
                type: "application/json;charset=utf-8"
            }
        );


        // Generate a temporary browser URL.

        objectURL = URL.createObjectURL(blob);


        // Create a temporary download link.

        anchor = document.createElement("a");

        anchor.href = objectURL;

        anchor.download = filename;

        anchor.style.display = "none";


        // Request the browser download.

        document.body.appendChild(anchor);

        anchor.click();


        return true;


    } catch (error) {

        throw new ConfigurationExportError(

            `Unable to download JSON: ${error.message}`
        );


    } finally {

        // Remove the temporary download element.

        if (anchor) {

            anchor.remove();
        }


        // Release the temporary URL after allowing
        // the browser to initiate the download.

        if (objectURL !== null) {

            const urlToRelease = objectURL;

            environment.setTimeout(() => {

                URL.revokeObjectURL(urlToRelease);

            }, 1000);
        }
    }
}


// ==========================================================
// Copy JSON text to clipboard
// ==========================================================

export async function copyJSON(
    text,
    environment = globalThis
) {

    if (
        typeof text !== "string" ||
        text.trim().length === 0
    ) {

        throw new ConfigurationExportError(
            "Clipboard content must be a non-empty string"
        );
    }


    // Accept valid JSON content only.

    try {

        JSON.parse(text);

    } catch (error) {

        throw new ConfigurationExportError(
            "Clipboard content must contain valid JSON"
        );
    }


    const clipboard =
        environment.navigator?.clipboard;


    // Clipboard access requires browser support
    // and appropriate security permissions.

    if (
        typeof clipboard?.writeText !== "function"
    ) {

        throw new ConfigurationExportError(
            "Browser clipboard API is unavailable"
        );
    }


    try {

        await clipboard.writeText(text);

        return true;


    } catch (error) {

        throw new ConfigurationExportError(

            `Unable to copy JSON: ${error.message}`
        );
    }
}


// ==========================================================
// Download learning configuration
// ==========================================================

export function downloadConfiguration(
    config,
    environment = globalThis
) {

    const text = serializeConfiguration(config);

    return downloadJSON(

        text,

        CONFIGURATION_FILENAME,

        environment
    );
}


// ==========================================================
// Copy learning configuration
// ==========================================================

export async function copyConfiguration(
    config,
    environment = globalThis
) {

    const text = serializeConfiguration(config);

    return copyJSON(

        text,

        environment
    );
}


// ==========================================================
// Download validated submission package
// ==========================================================

export async function downloadSubmissionPackage(
    submission,
    environment = globalThis,
    cryptoProvider = globalThis.crypto
) {

    const text = await serializeSubmissionPackage(

        submission,

        true,

        cryptoProvider
    );


    return downloadJSON(

        text,

        SUBMISSION_FILENAME,

        environment
    );
}


// ==========================================================
// Copy validated submission package
// ==========================================================

export async function copySubmissionPackage(
    submission,
    environment = globalThis,
    cryptoProvider = globalThis.crypto
) {

    const text = await serializeSubmissionPackage(

        submission,

        true,

        cryptoProvider
    );


    return copyJSON(

        text,

        environment
    );
}
