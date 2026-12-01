import {
    escapeHTML as e
} from "./charts.js";


// ==========================================================
// Configuration submission controls
// ==========================================================

export function renderConfigurationSubmissionControls(
    {
        hasChanges = false,
        busy = false,
        message = "",
        error = "",
        showInstructions = false
    } = {}
) {

    const disabled =
        !hasChanges || busy
            ? "disabled"
            : "";

    return `
        <section class="configuration-submission"
            aria-labelledby="configuration-submission-title">

            <h3 id="configuration-submission-title">
                Configuration submission
            </h3>

            <p class="muted">

                Export your proposed configuration changes
                for authenticated GitHub submission.

            </p>

            <div class="editor-actions">

                <button
                    type="button"
                    class="primary-button"
                    id="download-configuration-submission"
                    ${disabled}
                >
                    Download submission
                </button>

                <button
                    type="button"
                    id="copy-configuration-submission"
                    ${disabled}
                >
                    Copy submission JSON
                </button>

                <button
                    type="button"
                    id="show-submission-instructions"
                    aria-expanded="${showInstructions}"
                    aria-controls="submission-instructions"
                >
                    ${showInstructions
                        ? "Hide submission instructions"
                        : "Submission instructions"}
                </button>

            </div>

            <div
                id="configuration-submission-message"
                class="submission-message"
                role="status"
                aria-live="polite"
            >${e(message)}</div>

            <div
                id="configuration-submission-error"
                class="submission-error"
                role="alert"
            >${e(error)}</div>

            ${busy
                ? `
                    <p
                        class="muted"
                        role="status"
                    >
                        Preparing verified submission package...
                    </p>
                `
                : ""
            }

            <p class="muted submission-security-note">

                Exporting a submission does not save your
                configuration to GitHub. Permanent changes
                require authenticated submission and
                pull request review.

            </p>

            <div
                id="submission-instructions"
                ${showInstructions ? "" : "hidden"}
            >

                ${showInstructions
                    ? renderSubmissionInstructions()
                    : ""
                }

            </div>

        </section>
    `;
}


// ==========================================================
// Submission instructions
// ==========================================================


export function renderSubmissionInstructions() {

    return `
        <div class="submission-instructions">

            <h4>Submit configuration securely</h4>

            <p class="muted">

                Configuration changes are submitted through
                an authenticated local command-line interface.

                Your GitHub credentials are never stored
                in the dashboard.

            </p>


            <div class="submission-step">

                <h5>Step 1 — Download submission</h5>

                <p>

                    Review the configuration change summary
                    and download the verified JSON package.

                </p>

                <pre class="submission-command">learning-configuration-submission.json</pre>

            </div>


            <div class="submission-step">

                <h5>Step 2 — Open the repository</h5>

                <pre class="submission-command">cd ~/Robotics-AI-Learning-Tracker</pre>

            </div>


            <div class="submission-step">

                <h5>Step 3 — Verify GitHub authentication</h5>

                <pre class="submission-command">gh auth status</pre>

                <p class="muted">

                    Authentication and repository write
                    permissions are checked by the backend.

                </p>

            </div>


            <div class="submission-step">

                <h5>Step 4 — Locate the submission file</h5>

                <pre class="submission-command">SUBMISSION_FILE="$HOME/Downloads/learning-configuration-submission.json"

RECEIPT_FILE="$SUBMISSION_FILE.receipt.json"

ls -lh "$SUBMISSION_FILE"</pre>

                <p class="muted">

                    Adjust the path if your browser saved
                    the file in another directory or
                    assigned a different filename.

                </p>

            </div>


            <div class="submission-step">

                <h5>Step 5 — Preview submission</h5>

                <pre class="submission-command">python3 scripts/configuration.py submit "$SUBMISSION_FILE"</pre>

                <p class="muted">

                    Preview mode validates the submission,
                    checks the remote configuration and
                    displays proposed changes without
                    modifying the repository.

                </p>

            </div>


            <div class="submission-step">

                <h5>Step 6 — Prepare and authorize submission</h5>

                <p>Prepare a local commit and save a recovery receipt.</p>

                <pre class="submission-command">python3 scripts/configuration.py prepare "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE"</pre>

                <p>Inspect recovery status and preview the next operation.</p>

                <pre class="submission-command">python3 scripts/configuration.py recover "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE"

python3 scripts/configuration.py resume "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE"</pre>

                <p class="submission-warning">
                    Review the preview before explicitly authorizing a GitHub
                    branch and draft pull request. No automatic merge occurs.
                </p>

                <pre class="submission-command">python3 scripts/configuration.py resume "$SUBMISSION_FILE" --receipt "$RECEIPT_FILE" --apply</pre>

                <p class="muted">
                    Keep the original submission and receipt outside the repository.
                    If interrupted or the receipt already exists, skip preparation
                    and use recover, then resume with the same receipt. If recovery
                    reports a conflict or stale configuration, stop and review it.
                    For a new proposal, use a new receipt path.
                </p>

            </div>


            <div class="submission-step">

                <h5>Step 7 — Review and merge</h5>

                <p>

                    Review the configuration pull request,
                    verify automated tests and approve
                    the proposed changes manually.

                </p>

                <p class="muted">

                    The configuration is not permanently
                    saved until the pull request is merged.

                </p>

            </div>


            <div class="submission-step">

                <h5>Step 8 — Refresh the dashboard</h5>

                <p>

                    After an approved configuration change
                    has been merged, synchronize your
                    local repository with the updated
                    production configuration.

                    Refresh the dashboard to load
                    the updated configuration.

                </p>

            </div>


            <div class="submission-safety">

                <h5>Safety guarantees</h5>

                <ul>

                    <li>
                        No GitHub credentials stored
                        in browser JavaScript.
                    </li>

                    <li>
                        Submission fingerprints are validated.
                    </li>

                    <li>
                        Stale configuration changes
                        are rejected during submission checks.
                    </li>

                    <li>
                        Existing permanent track IDs
                        are protected.
                    </li>

                    <li>
                        Global learning start date
                        and timezone are protected.
                    </li>

                    <li>
                        No automatic pull request merge.
                    </li>

                </ul>

            </div>

        </div>
    `;
}



// ==========================================================
// Structured configuration change preview
// ==========================================================

const FIELD_LABELS = {
    name: "Track name",
    status: "Lifecycle status",
    minutes: "Study duration",
    start_date: "Start date",
    end_date: "End date",
    weekdays: "Scheduled weekdays",
    time: "Fixed time",
    prerequisite: "Prerequisite",
    keywords: "Classification keywords",
    completed_before_archive: "Completion history"
};


function formatChangeValue(field, value) {

    if (value === null) {
        return "null";
    }

    if (field === "minutes") {
        return `${value} minutes`;
    }

    if (Array.isArray(value)) {

        if (field === "weekdays") {

            const days = [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday"
            ];

            return value.map(
                day => days[day] ?? String(day)
            ).join(", ");
        }

        return value.join(", ");
    }

    if (typeof value === "boolean") {
        return value ? "Yes" : "No";
    }

    if (typeof value === "object") {
        return JSON.stringify(value);
    }

    return String(value);
}


function renderChangeField(change) {

    const label = Object.hasOwn(
        FIELD_LABELS,
        change.field
    )
        ? FIELD_LABELS[change.field]
        : change.field;

    const before = change.operation === "added"
        ? "Not configured"
        : formatChangeValue(
            change.field,
            change.before
        );

    const after = change.operation === "removed"
        ? "Not configured"
        : formatChangeValue(
            change.field,
            change.after
        );

    return `
        <div class="configuration-change-field">

            <strong>${e(label)}</strong>

            <div class="configuration-change-values">

                <span class="configuration-before">
                    ${e(before)}
                </span>

                <span aria-hidden="true">
                    &rarr;
                </span>

                <span class="configuration-after">
                    ${e(after)}
                </span>

            </div>

        </div>
    `;
}


function renderModifiedTrack(track) {

    return `
        <article class="configuration-change-track">

            <div class="configuration-change-heading">

                <strong>${e(track.name)}</strong>

                <span class="muted">
                    ${e(track.id)}
                </span>

            </div>

            ${track.changes.map(
                renderChangeField
            ).join("")}

        </article>
    `;
}


function renderAddedTrack(track) {

    return `
        <article class="configuration-change-track">

            <div class="configuration-change-heading">

                <strong>${e(track.name)}</strong>

                <span class="configuration-after">
                    Added
                </span>

            </div>

            <p class="muted">
                Track ID: ${e(track.id)}
            </p>

            ${Object.entries(track)
                .filter(([field]) => field !== "id")
                .map(([field, value]) => renderChangeField({
                    field,
                    operation: "added",
                    before: null,
                    after: value
                }))
                .join("")}

        </article>
    `;
}


export function renderConfigurationChangePreview(
    inspection
) {

    const summary = inspection.summary;

    const hasChanges =
        summary.added > 0 ||
        summary.modified > 0 ||
        summary.order_changed;

    return `
        <section class="configuration-change-preview">

            <h3>Configuration change summary</h3>

            <div class="configuration-summary-grid">

                <div>
                    <span class="muted">Added</span>
                    <strong>${e(summary.added)}</strong>
                </div>

                <div>
                    <span class="muted">Modified</span>
                    <strong>${e(summary.modified)}</strong>
                </div>

                <div>
                    <span class="muted">Unchanged</span>
                    <strong>${e(summary.unchanged)}</strong>
                </div>

            </div>

            ${!hasChanges
                ? `
                    <p class="muted">
                        No pending configuration changes.
                    </p>
                `
                : ""
            }

            ${inspection.modified.map(
                renderModifiedTrack
            ).join("")}

            ${inspection.added.map(
                renderAddedTrack
            ).join("")}

            ${summary.order_changed
                ? `
                    <article class="configuration-change-track">

                        <strong>Track order changed</strong>

                        <p class="configuration-before">
                            ${e(
                                inspection.ordering.before
                                    .join(" → ")
                            )}
                        </p>

                        <p class="configuration-after">
                            ${e(
                                inspection.ordering.after
                                    .join(" → ")
                            )}
                        </p>

                    </article>
                `
                : ""
            }

            <p class="muted submission-security-note">

                Preview only.
                Your repository configuration remains unchanged.

            </p>

        </section>
    `;
}
