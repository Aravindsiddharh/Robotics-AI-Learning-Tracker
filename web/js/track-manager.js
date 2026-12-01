
/**
 * Learning track configuration validation and management.
 *
 * Browser-side validation complements the authoritative
 * Python validation engine in scripts/tracks.py.
 */


// ==========================================================
// Supported track statuses
// ==========================================================

export const VALID_STATUSES = Object.freeze([
    "active",
    "blocked",
    "backlog",
    "completed",
    "paused",
    "archived"
]);


const TRACK_ID_PATTERN = /^[a-z][a-z0-9_-]*$/;

const RESERVED_TRACK_IDS = new Set([
    "rest",
    "review",
    "other"
]);

// ==========================================================
// Configuration validation error
// ==========================================================

export class TrackValidationError extends Error {

    constructor(message) {

        super(message);

        this.name = "TrackValidationError";
    }
}


// ==========================================================
// Validation helpers
// ==========================================================

function isObject(value) {

    return (
        value !== null &&
        typeof value === "object" &&
        !Array.isArray(value) &&
        (
            Object.getPrototypeOf(value) === Object.prototype ||
            Object.getPrototypeOf(value) === null
        )
    );
}


function hasField(object, field) {

    return Object.prototype.hasOwnProperty.call(
        object,
        field
    );
}


function isNonEmptyString(value) {

    return (
        typeof value === "string" &&
        value.trim().length > 0
    );
}


function isSingleLineString(value) {

    return (
        isNonEmptyString(value) &&
        !/[\r\n]/.test(value)
    );
}


function isValidTrackId(value) {

    return (
        typeof value === "string" &&
        !/[\r\n]/.test(value) &&
        TRACK_ID_PATTERN.test(value)
    );
}


// ==========================================================
// Date validation
// ==========================================================

export function validateDate(value, field = "date") {

    if (typeof value !== "string") {

        throw new TrackValidationError(
            `${field} must be a YYYY-MM-DD string`
        );
    }

    if (
        value.length !== 10 ||
        !/^\d{4}-\d{2}-\d{2}$/.test(value) ||
        value.startsWith("0000")
    ) {

        throw new TrackValidationError(
            `${field} must be a valid YYYY-MM-DD date`
        );
    }

    const parsed = new Date(
        `${value}T00:00:00.000Z`
    );

    if (
        Number.isNaN(parsed.getTime()) ||
        parsed.toISOString().slice(0, 10) !== value
    ) {

        throw new TrackValidationError(
            `${field} must be a valid YYYY-MM-DD date`
        );
    }

    return value;
}


// ==========================================================
// Individual track validation
// ==========================================================

export function validateTrack(track) {

    if (!isObject(track)) {

        throw new TrackValidationError(
            "Each track must be an object"
        );
    }

    const required = [
        "id",
        "name",
        "status",
        "minutes"
    ];

    for (const field of required) {

        if (!hasField(track, field)) {

            throw new TrackValidationError(
                `Missing required track field: ${field}`
            );
        }
    }

    const trackId = track.id;

    // Validate permanent track ID.

    if (!isValidTrackId(trackId)) {

        throw new TrackValidationError(
            `Invalid track ID: ${trackId}`
        );
    }

    if (RESERVED_TRACK_IDS.has(trackId)) {

        throw new TrackValidationError(
            `Reserved track ID: ${trackId}`
        );
    }

    // Validate track name.

    if (!isSingleLineString(track.name)) {

        throw new TrackValidationError(
            `${trackId}: name must be non-empty and single-line`
        );
    }

    // Validate configured status.

    if (!VALID_STATUSES.includes(track.status)) {

        throw new TrackValidationError(
            `${trackId}: invalid status`
        );
    }

    // Validate study duration.

    if (
        !Number.isSafeInteger(track.minutes) ||
        track.minutes <= 0
    ) {

        throw new TrackValidationError(
            `${trackId}: minutes must be a positive safe integer`
        );
    }

    // Validate optional scheduling dates.

    if (hasField(track, "start")) {

        validateDate(
            track.start,
            `${trackId}.start`
        );
    }

    if (hasField(track, "end")) {

        validateDate(
            track.end,
            `${trackId}.end`
        );
    }

    if (
        hasField(track, "start") &&
        hasField(track, "end") &&
        track.start > track.end
    ) {

        throw new TrackValidationError(
            `${trackId}: start date is after end date`
        );
    }

    // Validate permitted weekdays.

    if (hasField(track, "weekdays")) {

        const weekdays = track.weekdays;

        if (
            !Array.isArray(weekdays) ||
            weekdays.length === 0 ||
            Array.from(weekdays).some(day =>
                !Number.isInteger(day) ||
                day < 0 ||
                day > 6
            )
        ) {

            throw new TrackValidationError(
                `${trackId}: weekdays must contain integers from 0 to 6`
            );
        }

        if (new Set(weekdays).size !== weekdays.length) {

            throw new TrackValidationError(
                `${trackId}: duplicate weekdays`
            );
        }
    }

    // Validate fixed time label.

    if (
        hasField(track, "time") &&
        !isSingleLineString(track.time)
    ) {

        throw new TrackValidationError(
            `${trackId}: invalid time label`
        );
    }

    // Validate prerequisite.

    if (hasField(track, "prerequisite")) {

        if (!isValidTrackId(track.prerequisite)) {

            throw new TrackValidationError(
                `${trackId}: invalid prerequisite`
            );
        }

        if (track.prerequisite === trackId) {

            throw new TrackValidationError(
                `${trackId}: cannot depend on itself`
            );
        }
    }

    // Validate classification keywords.

    if (hasField(track, "keywords")) {

        const keywords = track.keywords;

        if (
            !Array.isArray(keywords) ||
            keywords.length === 0 ||
            Array.from(keywords).some(keyword =>
                !isNonEmptyString(keyword)
            )
        ) {

            throw new TrackValidationError(
                `${trackId}: invalid keywords`
            );
        }

        const normalized = keywords.map(keyword =>
            keyword.trim().toLowerCase()
        );

        if (
            new Set(normalized).size !== normalized.length
        ) {

            throw new TrackValidationError(
                `${trackId}: duplicate keywords`
            );
        }
    }

    // Validate preserved archive completion history.

    if (hasField(track, "completed_before_archive")) {

        if (
            typeof track.completed_before_archive !== "boolean"
        ) {

            throw new TrackValidationError(
                `${trackId}: completed_before_archive must be a boolean`
            );
        }

        if (track.status !== "archived") {

            throw new TrackValidationError(
                `${trackId}: completion history flag is only permitted for archived tracks`
            );
        }
    }

    return track;
}


// ==========================================================
// Prerequisite validation
// ==========================================================

export function validateDependencies(tracks) {

    const byId = new Map(
        tracks.map(track => [
            track.id,
            track
        ])
    );

    // Ensure every prerequisite exists.

    for (const track of tracks) {

        const prerequisite = track.prerequisite;

        if (
            prerequisite &&
            !byId.has(prerequisite)
        ) {

            throw new TrackValidationError(
                `${track.id}: unknown prerequisite ${prerequisite}`
            );
        }
    }

    // Detect circular dependencies.

    for (const track of tracks) {

        const visited = new Set();

        let current = track.id;

        while (current) {

            if (visited.has(current)) {

                throw new TrackValidationError(
                    `Circular prerequisite involving ${current}`
                );
            }

            visited.add(current);

            current = byId.get(current).prerequisite;
        }
    }
}


// ==========================================================
// Timezone validation
// ==========================================================

export function validateTimezone(timezone) {

    if (typeof timezone !== "string") {

        throw new TrackValidationError(
            "Timezone must be a string"
        );
    }

    try {

        if (/^[+-]/.test(timezone)) {

            throw new RangeError("Invalid named timezone");
        }

        new Intl.DateTimeFormat("en", {
            timeZone: timezone
        });

    } catch (error) {

        throw new TrackValidationError(
            `Invalid timezone: ${timezone}`
        );
    }

    return timezone;
}


// ==========================================================
// Full configuration validation
// ==========================================================

export function validateConfig(config) {

    if (!isObject(config)) {

        throw new TrackValidationError(
            "Learning configuration must be an object"
        );
    }

    const required = [
        "start_date",
        "timezone",
        "tracks"
    ];

    for (const field of required) {

        if (!hasField(config, field)) {

            throw new TrackValidationError(
                `Missing configuration field: ${field}`
            );
        }
    }

    validateDate(
        config.start_date,
        "start_date"
    );

    validateTimezone(
        config.timezone
    );

    if (!Array.isArray(config.tracks)) {

        throw new TrackValidationError(
            "Tracks must be a list"
        );
    }

    const identifiers = new Set();

    for (const track of config.tracks) {

        validateTrack(track);

        if (identifiers.has(track.id)) {

            throw new TrackValidationError(
                `Duplicate track ID: ${track.id}`
            );
        }

        identifiers.add(track.id);
    }

    validateDependencies(
        config.tracks
    );

    return config;
}


// ==========================================================
// Editable track fields
// ==========================================================

const EDITABLE_FIELDS = new Set([
    "name",
    "status",
    "minutes",
    "start",
    "end",
    "weekdays",
    "time",
    "prerequisite",
    "keywords"
]);


const OPTIONAL_FIELDS = new Set([
    "start",
    "end",
    "weekdays",
    "time",
    "prerequisite",
    "keywords"
]);


// ==========================================================
// Track retrieval
// ==========================================================

export function listTracks(config, status = null) {

    validateConfig(config);

    if (
        status !== null &&
        !VALID_STATUSES.includes(status)
    ) {

        throw new TrackValidationError(
            `Invalid status filter: ${status}`
        );
    }

    return structuredClone(

        config.tracks.filter(track =>

            status === null ||
            track.status === status
        )
    );
}


export function getTrack(config, trackId) {

    validateConfig(config);

    const track = config.tracks.find(
        item => item.id === trackId
    );

    if (!track) {

        throw new TrackValidationError(
            `Track not found: ${trackId}`
        );
    }

    return structuredClone(track);
}


// ==========================================================
// Track creation
// ==========================================================

export function addTrack(config, track) {

    validateConfig(config);

    validateTrack(track);

    const updated = structuredClone(config);

    updated.tracks.push(
        structuredClone(track)
    );

    return validateConfig(updated);
}


// ==========================================================
// Track modification
// ==========================================================

export function updateTrack(
    config,
    trackId,
    changes
) {

    validateConfig(config);

    if (!isObject(changes)) {

        throw new TrackValidationError(
            "Track changes must be an object"
        );
    }

    // Permanent identifiers must remain unchanged.

    if (hasField(changes, "id")) {

        throw new TrackValidationError(
            "Track IDs cannot be modified"
        );
    }

    // Reject unsupported editable fields.

    for (const field of Object.keys(changes)) {

        if (!EDITABLE_FIELDS.has(field)) {

            throw new TrackValidationError(
                `Unsupported editable field: ${field}`
            );
        }
    }

    // Never modify the original configuration.

    const updated = structuredClone(config);

    const track = updated.tracks.find(
        item => item.id === trackId
    );

    if (!track) {

        throw new TrackValidationError(
            `Track not found: ${trackId}`
        );
    }

    const previousStatus = track.status;

    const previouslyCompleted = (

        previousStatus === "completed" ||

        (
            previousStatus === "archived" &&
            track.completed_before_archive === true
        )
    );

    // Apply requested changes.

    for (const [field, value] of Object.entries(changes)) {

        if (
            value === null &&
            OPTIONAL_FIELDS.has(field)
        ) {

            delete track[field];

        } else {

            track[field] = structuredClone(value);
        }
    }

    // Preserve completion history when archiving.

    if (track.status === "archived") {

        if (previouslyCompleted) {

            track.completed_before_archive = true;

        } else {

            delete track.completed_before_archive;
        }

    } else {

        // Leaving archived status resets the archive flag.

        delete track.completed_before_archive;
    }

    // Reject invalid changes before returning.

    return validateConfig(updated);
}


// ==========================================================
// Track lifecycle management
// ==========================================================

export function setTrackStatus(
    config,
    trackId,
    status
) {

    return updateTrack(
        config,
        trackId,
        { status }
    );
}
