/**
 * Interactive learning track management interface.
 *
 * This module renders learning configuration independently
 * from historical analytics.
 */

import {
    VALID_STATUSES,
    validateConfig,
    listTracks,
    getTrack,
    addTrack,
    updateTrack,
    setTrackStatus
} from "./track-manager.js";

import {
    trackStatus
} from "./data.js";



// ==========================================================
// HTML escaping
// ==========================================================

function escapeHtml(value) {

    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}


// ==========================================================
// Display helpers
// ==========================================================

function formatStatus(status) {

    return status.charAt(0).toUpperCase() +
        status.slice(1);
}


const WEEKDAY_NAMES = [
    "Mon",
    "Tue",
    "Wed",
    "Thu",
    "Fri",
    "Sat",
    "Sun"
];


function formatWeekdays(track) {

    if (!track.weekdays) {

        return "Default schedule";
    }

    return track.weekdays
        .map(day => WEEKDAY_NAMES[day])
        .join(", ");
}


// ==========================================================
// Configuration summary
// ==========================================================

export function summarizeTracks(config) {

    validateConfig(config);

    const summary = {

        total: config.tracks.length,

        active: 0,
        blocked: 0,
        backlog: 0,
        paused: 0,
        completed: 0,
        archived: 0
    };

    for (const track of config.tracks) {

        summary[track.status]++;
    }

    return summary;
}


// ==========================================================
// Summary card rendering
// ==========================================================

function renderMetric(label, value) {

    return `
        <div class="metric">

            <div class="muted">
                ${escapeHtml(label)}
            </div>

            <div class="metric-value">
                ${escapeHtml(value)}
            </div>

        </div>
    `;
}


function renderSummary(config) {

    const summary = summarizeTracks(config);

    return `
        <div class="metrics">

            ${renderMetric(
                "Total tracks",
                summary.total
            )}

            ${renderMetric(
                "Configured active",
                summary.active
            )}

            ${renderMetric(
                "Blocked",
                summary.blocked
            )}

            ${renderMetric(
                "Backlog",
                summary.backlog
            )}

            ${renderMetric(
                "Paused",
                summary.paused
            )}

            ${renderMetric(
                "Completed",
                summary.completed
            )}

            ${renderMetric(
                "Archived",
                summary.archived
            )}

        </div>
    `;
}


// ==========================================================
// Status filter
// ==========================================================

function renderStatusFilter(selected) {

    const options = [
        "all",
        ...VALID_STATUSES
    ];

    return `
        <label for="track-status-filter">
            Configured status
        </label>

        <select id="track-status-filter">

            ${options.map(status => `

                <option
                    value="${escapeHtml(status)}"
                    ${status === selected ? "selected" : ""}
                >

                    ${escapeHtml(
                        status === "all"
                            ? "All tracks"
                            : formatStatus(status)
                    )}

                </option>

            `).join("")}

        </select>
    `;
}


// ==========================================================
// Track card rendering
// ==========================================================

export function renderTrackCard(
    track,
    config,
    today
) {

    const effectiveStatus = trackStatus(
        track,
        today,
        config
    );

    const prerequisite = config.tracks.find(

        item => item.id === track.prerequisite
    );

    const prerequisiteName = prerequisite

        ? prerequisite.name

        : "None";

    return `
        <article
            class="management-track"
            data-track-id="${escapeHtml(track.id)}"
        >

            <div class="track-header">

                <div>

                    <h3>
                        ${escapeHtml(track.name)}
                    </h3>

                    <p class="muted">

                        ID: ${escapeHtml(track.id)}

                    </p>

                </div>

                <span class="management-status">

                    ${escapeHtml(
                        formatStatus(effectiveStatus)
                    )}

                </span>

            </div>

            <div class="track-details">

                <div>

                    <span class="muted">
                        Configured status
                    </span>

                    <strong>
                        ${escapeHtml(
                            formatStatus(track.status)
                        )}
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        Study duration
                    </span>

                    <strong>
                        ${escapeHtml(track.minutes)} min
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        Start date
                    </span>

                    <strong>
                        ${escapeHtml(
                            track.start || "Default"
                        )}
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        End date
                    </span>

                    <strong>
                        ${escapeHtml(
                            track.end || "Not specified"
                        )}
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        Weekdays
                    </span>

                    <strong>
                        ${escapeHtml(
                            formatWeekdays(track)
                        )}
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        Fixed time
                    </span>

                    <strong>
                        ${escapeHtml(
                            track.time || "Flexible"
                        )}
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        Prerequisite
                    </span>

                    <strong>
                        ${escapeHtml(prerequisiteName)}
                    </strong>

                </div>

                <div>

                    <span class="muted">
                        Classification keywords
                    </span>

                    <strong>
                        ${escapeHtml(
                            track.keywords?.join(", ") ||
                            "Not configured"
                        )}
                    </strong>

                </div>

            </div>

            ${
                track.completed_before_archive === true

                    ? `
                        <p class="completion-history">

                            Previous completion preserved.

                        </p>
                    `

                    : ""
            }

            <div class="editor-actions">

                <button
                    type="button"
                    data-edit-track="${escapeHtml(track.id)}"
                >
                    Edit track
                </button>

            </div>

        </article>
    `;
}


// ==========================================================
// Manage Tracks page
// ==========================================================

export function renderTrackManager(
    config,
    today,
    filter = "all"
) {

    validateConfig(config);

    const tracks = listTracks(

        config,

        filter === "all"
            ? null
            : filter
    );

    return `

        <section class="panel">

            <h2>Learning track management</h2>

            <div class="editor-actions">

                <button
                    type="button"
                    id="add-learning-track"
                    class="primary-button"
                >
                    + Add learning track
                </button>

            </div>

            <p class="muted">

                Add and edit learning tracks using the
                temporary configuration workspace.

                Export a verified submission and use the authenticated
                CLI and pull request review to save changes permanently.

            </p>

        </section>

        ${renderSummary(config)}

        <section class="panel">

            <div class="management-toolbar">

                <h2>

                    Learning tracks (${tracks.length})

                </h2>

                <div class="management-filter">

                    ${renderStatusFilter(filter)}

                </div>

            </div>

            <div class="management-track-list">

                ${
                    tracks.length

                        ? tracks.map(track =>

                            renderTrackCard(
                                track,
                                config,
                                today
                            )

                        ).join("")

                        : `
                            <div class="empty">

                                No matching learning tracks.

                            </div>
                        `
                }

            </div>

        </section>
    `;
}


// ==========================================================
// Draft configuration management
// ==========================================================

export function createTrackDraft(config) {

    validateConfig(config);

    let original = structuredClone(config);
    let draft = structuredClone(config);

    return {

        getOriginal() {

            return structuredClone(original);
        },

        getConfig() {

            return structuredClone(draft);
        },

        hasChanges() {

            return JSON.stringify(original) !==
                JSON.stringify(draft);
        },

        add(track) {

            draft = addTrack(draft, track);

            return structuredClone(draft);
        },

        update(trackId, changes) {

            draft = updateTrack(
                draft,
                trackId,
                changes
            );

            return structuredClone(draft);
        },

        setStatus(trackId, status) {

            draft = setTrackStatus(
                draft,
                trackId,
                status
            );

            return structuredClone(draft);
        },

        reset() {

            draft = structuredClone(original);

            return structuredClone(draft);
        },

        replaceOriginal(config) {

            validateConfig(config);

            original = structuredClone(config);
            draft = structuredClone(config);

            return structuredClone(draft);
        }
    };
}


// ==========================================================
// Track editor form rendering
// ==========================================================

function renderInput(
    label,
    name,
    value = "",
    type = "text",
    attributes = ""
) {

    return `
        <label class="editor-field">

            <span>${escapeHtml(label)}</span>

            <input
                type="${escapeHtml(type)}"
                name="${escapeHtml(name)}"
                value="${escapeHtml(value)}"
                ${attributes}
            >

        </label>
    `;
}


export function renderTrackForm(
    config,
    trackId = null
) {

    validateConfig(config);

    const editing = trackId !== null;

    const track = editing

        ? getTrack(config, trackId)

        : {
            id: "",
            name: "",
            minutes: 60,
            status: "backlog"
        };

    return `

        <section class="panel track-editor">

            <h2>

                ${editing
                    ? "Edit learning track"
                    : "Add learning track"}

            </h2>

            <p class="muted">
                Changes are applied to the draft configuration
                only.
            </p>

            <form id="track-editor-form">

                <div class="editor-grid">

                    ${renderInput(
                        "Permanent track ID",
                        "id",
                        track.id,
                        "text",
                        editing
                            ? "readonly required"
                            : 'required pattern="[a-z][a-z0-9_\\-]*"'
                    )}

                    ${renderInput(
                        "Track name",
                        "name",
                        track.name,
                        "text",
                        "required"
                    )}

                    ${renderInput(
                        "Minutes per session",
                        "minutes",
                        track.minutes,
                        "number",
                        'required min="1" step="1"'
                    )}

                    <label class="editor-field">

                        <span>Configured status</span>

                        <select name="status">

                            ${VALID_STATUSES.map(status => `

                                <option
                                    value="${escapeHtml(status)}"
                                    ${track.status === status
                                        ? "selected"
                                        : ""}
                                >

                                    ${escapeHtml(
                                        formatStatus(status)
                                    )}

                                </option>

                            `).join("")}

                        </select>

                    </label>

                    ${renderInput(
                        "Start date (optional)",
                        "start",
                        track.start || "",
                        "date"
                    )}

                    ${renderInput(
                        "End date (optional)",
                        "end",
                        track.end || "",
                        "date"
                    )}

                    ${renderInput(
                        "Fixed study time (optional)",
                        "time",
                        track.time || ""
                    )}

                    <label class="editor-field">

                        <span>Prerequisite</span>

                        <select name="prerequisite">

                            <option value="">
                                None
                            </option>

                            ${config.tracks

                                .filter(item =>
                                    item.id !== track.id
                                )

                                .map(item => `

                                    <option
                                        value="${escapeHtml(item.id)}"
                                        ${track.prerequisite === item.id
                                            ? "selected"
                                            : ""}
                                    >

                                        ${escapeHtml(item.name)}

                                    </option>

                                `).join("")}

                        </select>

                    </label>

                </div>

                <fieldset class="editor-weekdays">

                    <legend>
                        Study weekdays
                    </legend>

                    <label class="weekday-option">

                        <input
                            type="checkbox"
                            name="default_weekdays"
                            value="yes"
                            ${!track.weekdays ? "checked" : ""}
                        >

                        Use default schedule

                    </label>

                    <div class="weekday-options">

                        ${WEEKDAY_NAMES.map((day, index) => `

                            <label class="weekday-option">

                                <input
                                    type="checkbox"
                                    name="weekdays"
                                    value="${index}"
                                    ${track.weekdays?.includes(index)
                                        ? "checked"
                                        : ""}
                                >

                                ${escapeHtml(day)}

                            </label>

                        `).join("")}

                    </div>

                    <p class="muted">
                        The scheduler treats Sunday as a rest day.
                        Default schedule follows the existing
                        scheduling rules.
                    </p>

                </fieldset>

                <label class="editor-field">

                    <span>
                        Classification keywords
                    </span>

                    <textarea
                        name="keywords"
                        rows="3"
                        placeholder="Comma-separated keywords"
                    >${escapeHtml(
                        track.keywords?.join(", ") || ""
                    )}</textarea>

                </label>

                <p
                    id="track-editor-error"
                    class="error"
                    role="alert"
                ></p>

                <div class="editor-actions">

                    <button
                        type="button"
                        id="cancel-track-editor"
                    >
                        Cancel
                    </button>

                    <button
                        type="submit"
                        class="primary-button"
                    >

                        ${editing
                            ? "Apply changes to draft"
                            : "Add track to draft"}

                    </button>

                </div>

            </form>

        </section>
    `;
}




// ==========================================================
// Convert form data into track configuration
// ==========================================================

export function parseTrackForm(
    formData,
    editing = false
) {

    const keywords = String(
        formData.get("keywords") ?? ""
    )
        .split(",")
        .map(keyword => keyword.trim())
        .filter(Boolean);

    const defaultWeekdays = formData.has(
        "default_weekdays"
    );

    const weekdays = formData
        .getAll("weekdays")
        .map(Number);

    const track = {

        name: String(
            formData.get("name") ?? ""
        ).trim(),

        minutes: Number(
            formData.get("minutes") ?? ""
        ),

        status: String(
            formData.get("status") ?? ""
        ),

        start: formData.get("start") || null,

        end: formData.get("end") || null,

        time: String(
            formData.get("time") ?? ""
        ).trim() || null,

        prerequisite:
            formData.get("prerequisite") || null,

        weekdays: defaultWeekdays
            ? null
            : weekdays,

        keywords: keywords.length
            ? keywords
            : null
    };

    // Editing requires null values to remove optional fields.

    if (editing) {

        return track;
    }

    // New tracks require an identifier.

    track.id = String(
        formData.get("id") ?? ""
    ).trim();

    // Optional fields should be absent rather than null.

    for (const field of Object.keys(track)) {

        if (track[field] === null) {

            delete track[field];
        }
    }

    return track;
}
