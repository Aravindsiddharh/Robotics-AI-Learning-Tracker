import {
    loadData,
    filterData,
    percentage,
    trackStatus
} from "./data.js";

import {
    barChart,
    escapeHTML as e
} from "./charts.js";

import {
    renderTrackManager,
    createTrackDraft,
    renderTrackForm,
    parseTrackForm
} from "./track-editor.js";

import {
    renderConfigurationSubmissionControls,
    renderConfigurationChangePreview
} from "./configuration-panel.js";

import {
    inspectDraftChanges
} from "./configuration-diff.js";

import {
    createDraftSubmission,
    downloadSubmissionPackage,
    copySubmissionPackage,
    verifySubmissionAgainstBase,
    canonicalStringify,
    SUBMISSION_FILENAME
} from "./configuration.js";

const content = document.querySelector("#content");
const notice = document.querySelector("#notice");
const period = document.querySelector("#period");

const pageTitle = document.querySelector("#page-title");

let data = null;
let currentPage = "overview";

let managementFilter = "all";

let managementDraft = null;

let editorMode = null;

let editingTrackId = null;

let showConfigurationPreview = false;

let submissionBusy = false;

let refreshBusy = false;

let submissionMessage = "";

let submissionError = "";

let showSubmissionInstructions = false;

const titles = {
    overview: "Overview",
    learning: "Learning Tracks",
    manage: "Manage Tracks",
    development: "Technical Development",
    calendar: "Daily Activity",
    backlog: "Learning Backlog",
    reports: "Learning Reports",
    settings: "Settings"
};


function percent(value) {

    return value == null
        ? "N/A"
        : `${value.toFixed(1)}%`;
}


function display(value) {

    return value == null ? "N/A" : e(value);
}


function metric(label, value, description = "") {

    return `
        <article class="metric">
            <div class="muted">${e(label)}</div>
            <div class="metric-value">${e(value)}</div>
            <div class="muted">${e(description)}</div>
        </article>
    `;
}


function panel(title, body) {

    return `
        <section class="panel">
            <h2>${e(title)}</h2>
            ${body}
        </section>
    `;
}


function table(headers, rows) {

    if (!rows.length) {

        return `
            <div class="empty">
                No records available.
            </div>
        `;
    }

    return `
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        ${headers.map(h =>
                            `<th>${e(h)}</th>`
                        ).join("")}
                    </tr>
                </thead>
                <tbody>
                    ${rows.map(row => `
                        <tr>
                            ${row.map(cell =>
                                `<td>${cell}</td>`
                            ).join("")}
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
    `;
}


function overview(view) {

    const s = view.summary;

    const metrics = `
        <div class="metrics">

            ${metric(
                "Task completion",
                percent(s.completion),
                `${s.completed} of ${s.total} tasks`
            )}

            ${metric(
                "Completed task hours",
                `${s.completedHours.toFixed(2)} h`,
                `${s.plannedHours.toFixed(1)} h planned`
            )}

            ${metric(
                "Actual study hours",
                `${s.actualHours.toFixed(1)} h`,
                "Manually reported duration"
            )}

            ${metric(
                "Learning streak",
                `${s.streak} days`,
                `Longest: ${s.longestStreak} days`
            )}

            ${metric(
                "Technical commits",
                s.totalCommits,
                `${s.activeRepositories} active repositories`
            )}

            ${metric(
                "Learning consistency",
                percent(s.consistency)
            )}

            ${metric(
                "Schedule adherence",
                percent(s.adherence)
            )}

            ${metric(
                "Pending tasks",
                s.pending
            )}

            ${metric(
                "Development days",
                s.developmentDays
            )}

        </div>
    `;

    const studyRows = view.daily.map(day => ({
        label: day.date.slice(5),

        planned: day.planned == null
            ? null : day.planned / 60,

        completed: day.completedMinutes == null
            ? null : day.completedMinutes / 60,

        actual: day.actual == null
            ? null : day.actual / 60
    }));

    const commitRows = view.daily.map(day => ({
        label: day.date.slice(5),
        commits: day.commits
    }));

    return metrics +

        panel(
            "Study performance (hours)",
            barChart(studyRows, [
                {key: "planned", label: "Planned"},
                {key: "completed", label: "Completed"},
                {key: "actual", label: "Actual"}
            ])
        ) +

        panel(
            "Technical development activity",
            barChart(commitRows, [
                {key: "commits", label: "Commits"}
            ])
        );
}




function learning(view) {

    const config = getEffectiveLearningConfig();

    const tracks = config.tracks.map(track => {

        const values = view.tracks[track.id] || {
            completed: 0,
            total: 0
        };

        const progress = percentage(
            values.completed,
            values.total
        );

        const status = trackStatus(
            track,
            view.today,
            config
        );

        return `

            <article class="track">

                <div class="track-header">

                    <strong>
                        ${e(track.name)}
                    </strong>

                    <span class="status">${e(status)}</span>

                </div>

                <div
                    class="progress"
                    role="progressbar"
                    aria-label="${e(track.name)}"
                    aria-valuenow="${progress || 0}"
                    aria-valuemin="0"
                    aria-valuemax="100"
                >

                    <div
                        class="progress-fill"
                        style="width:${Math.min(
                            100,
                            Math.max(0, progress || 0)
                        )}%"
                    >
                    </div>

                </div>

                <p class="muted">

                    ${e(track.minutes)} min/session ·

                    ${values.completed}/${values.total} tasks ·

                    ${percent(progress)}

                </p>

                ${track.time

                    ? `<p class="muted">${e(track.time)}</p>`

                    : ""
                }

            </article>

        `;
    }).join("");

    return panel(

        "Learning track performance",

        tracks
    );
}



function development(view) {

    const owner = data.repositories.owner;

    const repositories = data.repositories.repositories
        .filter(repo => repo.enabled !== false);

    const rows = repositories.map(repo => [

        `<a href="https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(repo.name)}"
            target="_blank" rel="noopener noreferrer">
            ${e(repo.name)}
        </a>`,

        e(repo.track),
        e((repo.branches || ["main"]).join(", ")),
        view.byRepository[repo.name] || 0
    ]);

    const recent = [...view.commits]
        .sort((a, b) =>
            String(b.timestamp).localeCompare(
                String(a.timestamp)
            )
        )
        .slice(0, 30)
        .map(commit => [

            e(commit.date),
            e(commit.repository),

            `<a href="https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(commit.repository)}/commit/${encodeURIComponent(commit.sha)}"
                target="_blank" rel="noopener noreferrer">
                ${e(commit.message)}
            </a>`
        ]);

    return `

        <div class="metrics">

            ${metric(
                "Total commits",
                view.summary.totalCommits
            )}

            ${metric(
                "Active repositories",
                view.summary.activeRepositories
            )}

            ${metric(
                "Development days",
                view.summary.developmentDays
            )}

        </div>

        ${panel(
            "Tracked repositories",
            table(
                ["Repository", "Track", "Branches", "Commits"],
                rows
            )
        )}

        ${panel(
            "Recent commits",
            table(
                ["Date", "Repository", "Commit"],
                recent
            )
        )}

    `;
}


function calendar(view) {

    const rows = [...view.daily]
        .reverse()
        .map(day => [
            e(day.date),
            display(day.planned),
            display(day.actual),
            display(day.completed),
            display(day.pending),
            day.commits
        ]);

    return panel(
        "Daily learning history",
        table([
            "Date",
            "Planned minutes",
            "Actual minutes",
            "Completed",
            "Pending",
            "Commits"
        ], rows)
    );
}




function backlog(view) {

    const config = getEffectiveLearningConfig();

    const rows = view.backlog.map(task => [

        e(task.date),

        e(task.track),

        e(task.description),

        `<a href="https://github.com/Aravindsiddharh/Robotics-AI-Learning-Tracker/issues/${encodeURIComponent(task.issue)}"
            target="_blank"
            rel="noopener noreferrer">

            #${e(task.issue)}

        </a>`
    ]);

    const upcoming = config.tracks

        .filter(track =>

            ["blocked", "backlog"].includes(

                trackStatus(
                    track,
                    view.today,
                    config
                )
            )
        )

        .map(track => [

            e(track.name),

            e(trackStatus(
                track,
                view.today,
                config
            )),

            e(track.prerequisite || "None")
        ]);

    return panel(

        `Pending tasks (${rows.length})`,

        table(

            ["Date", "Track", "Task", "Issue"],

            rows
        )

    ) + panel(

        "Upcoming learning tracks",

        table(

            ["Track", "Status", "Prerequisite"],

            upcoming
        )
    );
}




function reports() {

    const base =
        "https://github.com/Aravindsiddharh/" +
        "Robotics-AI-Learning-Tracker/tree/main/reports";

    return panel("Weekly reports", `

        <p>Generated after each completed learning week.</p>

        <p class="muted">
            First expected report: December 7, 2026.
        </p>

        <a href="${base}/weekly"
           target="_blank" rel="noopener noreferrer">
            Browse weekly reports on GitHub
        </a>

    `) + panel("Monthly reports", `

        <p>Generated after each completed learning month.</p>

        <p class="muted">
            First expected report: January 1, 2027.
        </p>

        <a href="${base}/monthly"
           target="_blank" rel="noopener noreferrer">
            Browse monthly reports on GitHub
        </a>

        <p class="muted">
            Report directories may not exist until
            the first report is generated.
        </p>

    `);
}



function settings() {

    const hasChanges =
        managementDraft?.hasChanges() || false;

    const originalPanel = panel(

        "Original learning configuration",

        `

            <p class="muted">

                Configuration loaded from the repository.
                Draft changes do not modify this configuration.

            </p>

            <pre>${e(JSON.stringify(
                data.learning,
                null,
                2
            ))}</pre>

        `
    );

    const draftPanel = hasChanges

        ? panel(

            "Draft learning configuration",

            `

                <p class="draft-indicator draft-pending">

                    Unsaved configuration changes

                </p>

                <p class="muted">

                    Temporary configuration currently
                    used for dashboard previews.

                </p>

                <pre>${e(JSON.stringify(
                    getEffectiveLearningConfig(),
                    null,
                    2
                ))}</pre>

            `
        )

        : "";

    const repositoryPanel = panel(

        "Repository configuration",

        `

            <pre>${e(JSON.stringify(
                data.repositories,
                null,
                2
            ))}</pre>

        `
    );

    return originalPanel +

        draftPanel +

        repositoryPanel;
}


// ==========================================================
// Effective dashboard configuration
// ==========================================================

function getEffectiveLearningConfig() {

    if (managementDraft) {

        return managementDraft.getConfig();
    }

    return data.learning;
}


function getEffectiveDashboardData() {

    return {

        ...data,

        learning: getEffectiveLearningConfig()
    };
}

function renderDraftChangePreview() {

    try {

        const inspection = inspectDraftChanges(
            managementDraft
        );

        return renderConfigurationChangePreview(
            inspection
        );

    } catch (error) {

        return `
            <p class="error" role="alert">
                Unable to inspect configuration:
                ${e(error.message)}
            </p>
        `;
    }
}

function manage(view) {

    if (!managementDraft) {

        managementDraft = createTrackDraft(
            data.learning
        );
    }

    const config = managementDraft.getConfig();

    const hasChanges = managementDraft.hasChanges();

    if (editorMode !== null) {

        return renderTrackForm(
            config,
            editorMode === "edit"
                ? editingTrackId
                : null
        );
    }

    const draftPanel = `

        <section class="panel">

            <h2>Configuration workspace</h2>

            <p class="draft-indicator
                ${hasChanges ? "draft-pending" : ""}">

                ${hasChanges
                    ? "Unsaved configuration changes"
                    : "No pending configuration changes"}

            </p>

            <p class="muted">

                Changes are stored temporarily in memory.
                Your repository configuration remains unchanged.

            </p>

            <div class="editor-actions">

                <button
                    type="button"
                    id="preview-configuration"
                >

                    ${showConfigurationPreview
                        ? "Hide configuration"
                        : "Preview configuration"}

                </button>

                <button
                    type="button"
                    id="reset-configuration"
                    ${hasChanges ? "" : "disabled"}
                >
                    Reset changes
                </button>

            </div>

            ${showConfigurationPreview

                ? `
                    <pre class="configuration-preview">${e(
                        JSON.stringify(config, null, 2)
                    )}</pre>
                `

                : ""
            }

            ${hasChanges
                ? renderDraftChangePreview()
                : ""
            }

            ${renderConfigurationSubmissionControls({
                    hasChanges,
                    busy: submissionBusy,
                    message: submissionMessage,
                    error: submissionError,
                    showInstructions: showSubmissionInstructions
                })}

        </section>
    `;

    return draftPanel +

        renderTrackManager(
            config,
            view.today,
            managementFilter
        );
}

function clearSubmissionFeedback() {

    submissionMessage = "";

    submissionError = "";
}




async function exportConfigurationSubmission(operation) {

    if (!["download", "copy"].includes(operation)) {

        return;
    }

    if (
        submissionBusy ||
        refreshBusy ||
        !managementDraft ||
        !managementDraft.hasChanges() ||
        editorMode !== null
    ) {

        return;
    }

    const activeDraft = managementDraft;

    let originalSnapshot = null;
    let proposedSnapshot = null;
    let proposedCanonical = null;

    submissionBusy = true;

    clearSubmissionFeedback();

    try {

        originalSnapshot = activeDraft.getOriginal();

        proposedSnapshot = activeDraft.getConfig();

        proposedCanonical = canonicalStringify(
            proposedSnapshot
        );

        render();

        const submission = await createDraftSubmission({
            getOriginal: () => originalSnapshot,
            getConfig: () => proposedSnapshot
        });

        await verifySubmissionAgainstBase(
            submission,
            originalSnapshot
        );

        if (
            managementDraft !== activeDraft ||
            canonicalStringify(
                activeDraft.getConfig()
            ) !== proposedCanonical
        ) {

            throw new Error(
                "Configuration changed during export. " +
                "Review your changes and try again."
            );
        }

        if (operation === "download") {

            await downloadSubmissionPackage(
                submission
            );

        } else {

            await copySubmissionPackage(
                submission
            );
        }

        if (
            managementDraft !== activeDraft ||
            canonicalStringify(
                activeDraft.getConfig()
            ) !== proposedCanonical
        ) {

            return;
        }

        submissionMessage =
            operation === "download"

                ? `Submission download initiated: ${SUBMISSION_FILENAME}. ` +
                  "Your configuration is still unsaved."

                : "Submission JSON copied to clipboard. " +
                  "Your configuration is still unsaved.";

    } catch (error) {

        if (managementDraft === activeDraft) {

            submissionError =
                error instanceof Error

                    ? error.message

                    : "Unable to export configuration submission.";
        }

    } finally {

        submissionBusy = false;

        render();
    }
}


function closeTrackEditor() {

    editorMode = null;

    editingTrackId = null;
}


function bindTrackManagerEvents() {

    const statusFilter = document.querySelector(
        "#track-status-filter"
    );

    if (statusFilter) {

        statusFilter.addEventListener(
            "change",
            event => {

                managementFilter = event.target.value;

                render();
            }
        );
    }


    // Open the Add Track form.

    const addButton = document.querySelector(
        "#add-learning-track"
    );

    if (addButton) {

        addButton.addEventListener("click", () => {

            if (submissionBusy) {

                return;
            }

            editorMode = "add";

            editingTrackId = null;

            render();

            window.scrollTo(0, 0);
        });
    }


    // Open the Edit Track form.

    document.querySelectorAll("[data-edit-track]")
        .forEach(button => {

            button.addEventListener("click", () => {

                if (submissionBusy) {

                    return;
                }

                editorMode = "edit";

                editingTrackId = button.dataset.editTrack;

                render();

                window.scrollTo(0, 0);
            });
        });


    // Toggle JSON configuration preview.

    const previewButton = document.querySelector(
        "#preview-configuration"
    );

    if (previewButton) {

        previewButton.addEventListener("click", () => {

            showConfigurationPreview =
                !showConfigurationPreview;

            render();
        });
    }

    // Download verified configuration submission.

    const downloadSubmissionButton = document.querySelector(
        "#download-configuration-submission"
    );

    if (downloadSubmissionButton) {

        downloadSubmissionButton.addEventListener(
            "click",
            () => exportConfigurationSubmission("download")
        );
    }


    // Copy verified configuration submission.

    const copySubmissionButton = document.querySelector(
        "#copy-configuration-submission"
    );

    if (copySubmissionButton) {

        copySubmissionButton.addEventListener(
            "click",
            () => exportConfigurationSubmission("copy")
        );
    }

    // Toggle configuration submission instructions.

    const instructionsButton = document.querySelector(
        "#show-submission-instructions"
    );

    if (instructionsButton) {

        instructionsButton.addEventListener(
            "click",
            () => {

                showSubmissionInstructions =
                    !showSubmissionInstructions;

                render();
            }
        );
    }

    // Reset the draft configuration.

    const resetButton = document.querySelector(
        "#reset-configuration"
    );

    if (resetButton) {

        resetButton.addEventListener("click", () => {

            if (
                submissionBusy ||
                !managementDraft ||
                !managementDraft.hasChanges()
            ) {

                return;
            }

            const confirmed = window.confirm(
                "Discard all pending configuration changes?"
            );

            if (!confirmed) {

                return;
            }

            managementDraft.reset();

            clearSubmissionFeedback();

            showSubmissionInstructions = false;

            closeTrackEditor();

            managementFilter = "all";

            showConfigurationPreview = false;

            render();
        });
    }
}


function bindTrackEditorEvents() {

    const form = document.querySelector(
        "#track-editor-form"
    );

    if (!form) {

        return;
    }

    const errorElement = document.querySelector(
        "#track-editor-error"
    );


    // Enable custom weekdays only when needed.

    const defaultWeekdays = form.querySelector(
        '[name="default_weekdays"]'
    );

    const weekdayInputs = form.querySelectorAll(
        '[name="weekdays"]'
    );

    function syncWeekdayInputs() {

        weekdayInputs.forEach(input => {

            input.disabled = defaultWeekdays.checked;
        });
    }

    if (defaultWeekdays) {

        defaultWeekdays.addEventListener(
            "change",
            syncWeekdayInputs
        );

        syncWeekdayInputs();
    }


    // Cancel editing without modifying the draft.

    const cancelButton = document.querySelector(
        "#cancel-track-editor"
    );

    if (cancelButton) {

        cancelButton.addEventListener("click", () => {

            closeTrackEditor();

            clearSubmissionFeedback();

            managementFilter = "all";

            render();
        });
    }


    // Validate and apply form data.

    form.addEventListener("submit", event => {

        event.preventDefault();
        if (submissionBusy) {

            return;
        }

        if (errorElement) {

            errorElement.textContent = "";
        }

        try {

            const formData = new FormData(form);

            const editing = editorMode === "edit";

            const values = parseTrackForm(
                formData,
                editing
            );

            // Preserve unchanged existing classification keywords.

            if (editing) {

                const existingTrack = managementDraft
                    .getConfig()
                    .tracks
                    .find(track => track.id === editingTrackId);

                const originalKeywords =
                    existingTrack.keywords?.join(", ") || "";

                if (formData.get("keywords") === originalKeywords) {

                    delete values.keywords;
                }
            }

            // Apply validated changes to the draft.

            if (editing) {

                managementDraft.update(
                    editingTrackId,
                    values
                );

            } else {

                managementDraft.add(values);
            }

        } catch (error) {

            if (errorElement) {

                errorElement.textContent = error.message;
            }

            return;
        }

        closeTrackEditor();

        managementFilter = "all";

        render();
    });

}



function syncSubmissionControls() {

    const operationBusy =
        submissionBusy || refreshBusy;

    const refreshButton = document.querySelector(
        "#refresh"
    );

    if (refreshButton) {

        refreshButton.disabled = operationBusy;
    }

    if (currentPage !== "manage") {

        return;
    }

    const addButton = document.querySelector(
        "#add-learning-track"
    );

    if (addButton) {

        addButton.disabled = operationBusy;
    }

    document.querySelectorAll("[data-edit-track]")
        .forEach(button => {

            button.disabled = operationBusy;
        });

    const resetButton = document.querySelector(
        "#reset-configuration"
    );

    if (resetButton) {

        resetButton.disabled =
            operationBusy ||
            !managementDraft?.hasChanges();
    }

    for (const selector of [
        "#download-configuration-submission",
        "#copy-configuration-submission"
    ]) {

        const button = document.querySelector(selector);

        if (button) {

            button.disabled =
                operationBusy ||
                !managementDraft?.hasChanges() ||
                editorMode !== null;
        }
    }

    document.querySelectorAll(
        '#track-editor-form button[type="submit"]'
    ).forEach(button => {

        button.disabled = operationBusy;
    });
}


function render() {

    if (!data) {

        return;
    }

    // Use the effective configuration for dashboard analytics.

    const effectiveData = getEffectiveDashboardData();

    const view = filterData(

        effectiveData,

        period.value
    );

    const pages = {

        overview,
        learning,
        manage,
        development,
        calendar,
        backlog,
        reports,
        settings
    };

    pageTitle.textContent = titles[currentPage];

    const start = effectiveData.learning.start_date;

    const hasDraftChanges =
        managementDraft?.hasChanges() || false;


    // Display the appropriate page notice.

    if (currentPage === "manage") {

        notice.textContent =
            "Manage your learning configuration.";

    } else {

        const originalNotice = view.today < start

            ? `Learning begins on ${start}.`

            : `Selected period: ${view.range.start} to ${view.range.end}`;

        notice.textContent = hasDraftChanges

            ? `Draft preview active — ${originalNotice}`

            : originalNotice;
    }


    // Disable period filtering on configuration pages.

    period.disabled = [

        "reports",
        "settings",
        "manage"

    ].includes(currentPage);


    // Render the selected dashboard page.

    content.innerHTML = pages[currentPage](view);

    syncSubmissionControls();
    // Bind the appropriate management events.

    if (currentPage === "manage") {

        if (editorMode !== null) {

            bindTrackEditorEvents();

        } else {

            bindTrackManagerEvents();
        }
    }
}




async function refresh() {

    if (submissionBusy || refreshBusy) {

        return;
    }

    if (
        managementDraft?.hasChanges() ||
        editorMode !== null
    ) {

        const confirmed = window.confirm(

            "Refreshing will discard pending " +
            "configuration changes and open forms. Continue?"
        );

        if (!confirmed) {

            return;
        }
    }

    const button = document.querySelector(
        "#refresh"
    );

    refreshBusy = true;

    button.disabled = true;

    syncSubmissionControls();

    try {

        data = await loadData();

        managementDraft = null;

        managementFilter = "all";

        showConfigurationPreview = false;

        showSubmissionInstructions = false;

        clearSubmissionFeedback();

        closeTrackEditor();

        document.querySelector("#last-updated")
            .textContent =
                `Analytics as of: ${data.analytics.as_of_date}`;

        render();

    } catch (error) {

        notice.textContent =
            "Unable to load dashboard data.";

        content.innerHTML = `

            <p class="error">
                ${e(error.message)}
            </p>

            <p>
                Run the HTTP server from the repository root
                and open /web/ in your browser.
            </p>
        `;

    } finally {

        refreshBusy = false;
        syncSubmissionControls();
    }
}




document.querySelectorAll("[data-page]").forEach(button => {

    button.addEventListener("click", () => {

        const nextPage = button.dataset.page;

        if (nextPage === currentPage) {

            return;
        }

        if (editorMode !== null) {

            const confirmed = window.confirm(

                "Discard the open track editor form?"
            );

            if (!confirmed) {

                return;
            }

            closeTrackEditor();
        }

        currentPage = nextPage;

        window.scrollTo(0, 0);

        document.querySelectorAll("[data-page]")
            .forEach(item => {

                item.classList.toggle(
                    "active",
                    item === button
                );
            });

        render();
    });
});



period.addEventListener("change", render);

document.querySelector("#refresh")
    .addEventListener("click", refresh);


const themeButton = document.querySelector("#theme-toggle");


function applyTheme(theme) {

    document.documentElement.dataset.theme = theme;

    themeButton.textContent =
        theme === "dark"
            ? "Light mode"
            : "Dark mode";

    localStorage.setItem("learning-theme", theme);
}


applyTheme(
    localStorage.getItem("learning-theme") || "dark"
);


themeButton.addEventListener("click", () => {

    const current =
        document.documentElement.dataset.theme;

    applyTheme(
        current === "dark" ? "light" : "dark"
    );
});

window.addEventListener?.("beforeunload", event => {

    if (
        managementDraft?.hasChanges() ||
        editorMode !== null
    ) {

        event.preventDefault();

        event.returnValue = true;
    }
});

refresh();
