
import {
    loadData,
    filterData,
    percentage
} from "./data.js";

import {
    barChart,
    escapeHTML as e
} from "./charts.js";


const content = document.querySelector("#content");
const notice = document.querySelector("#notice");
const period = document.querySelector("#period");

const pageTitle = document.querySelector("#page-title");

let data = null;
let currentPage = "overview";

const titles = {
    overview: "Overview",
    learning: "Learning Tracks",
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
                "Study hours",
                `${s.actualHours.toFixed(1)} h`,
                `${s.plannedHours.toFixed(1)} h planned`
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


function trackStatus(track, today) {

    if (track.status !== "active") {
        return track.status;
    }

    if (track.prerequisite) {

        const required = data.learning.tracks.find(
            t => t.id === track.prerequisite
        );

        if (required?.status !== "completed") {
            return "blocked";
        }
    }

    const start = track.start ||
        data.learning.start_date;

    if (today < start) {
        return "scheduled";
    }

    if (track.end && today > track.end) {
        return "schedule ended";
    }

    return "active";
}


function learning(view) {

    const tracks = data.learning.tracks.map(track => {

        const values = view.tracks[track.id] || {
            completed: 0,
            total: 0
        };

        const progress = percentage(
            values.completed, values.total
        );

        const status = trackStatus(
            track, view.today
        );

        return `
            <article class="track">

                <div class="track-header">
                    <strong>${e(track.name)}</strong>
                    <span class="status">${e(status)}</span>
                </div>

                <div class="progress"
                     role="progressbar"
                     aria-label="${e(track.name)}"
                     aria-valuenow="${progress || 0}"
                     aria-valuemin="0"
                     aria-valuemax="100">

                    <div class="progress-fill"
                         style="width:${Math.min(
                             100,
                             Math.max(0, progress || 0)
                         )}%">
                    </div>

                </div>

                <p class="muted">
                    ${e(track.minutes)} min/session ·
                    ${values.completed}/${values.total} tasks ·
                    ${percent(progress)}
                </p>

                ${track.time
                    ? `<p class="muted">${e(track.time)}</p>`
                    : ""}

            </article>
        `;
    }).join("");

    return panel("Learning track performance", tracks);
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

    const rows = view.backlog.map(task => [

        e(task.date),

        e(task.track),

        e(task.description),

        `<a href="https://github.com/Aravindsiddharh/Robotics-AI-Learning-Tracker/issues/${encodeURIComponent(task.issue)}"
            target="_blank" rel="noopener noreferrer">
            #${e(task.issue)}
        </a>`
    ]);

    const upcoming = data.learning.tracks
        .filter(track =>

            ["blocked", "backlog"].includes(
                trackStatus(track, view.today)
            )
        )
        .map(track => [
            e(track.name),
            e(trackStatus(track, view.today)),
            e(track.prerequisite || "None")
        ]);

    return panel(
        `Pending tasks (${rows.length})`,
        table(["Date", "Track", "Task", "Issue"], rows)
    ) + panel(
        "Upcoming learning tracks",
        table(["Track", "Status", "Prerequisite"], upcoming)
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

    return panel("Learning configuration", `

        <p class="muted">
            Read-only configuration in v2.0.0.
        </p>

        <pre>${e(JSON.stringify(
            data.learning, null, 2
        ))}</pre>

    `) + panel("Repository configuration", `

        <pre>${e(JSON.stringify(
            data.repositories, null, 2
        ))}</pre>

    `);
}


function render() {

    if (!data) {
        return;
    }

    const view = filterData(
        data, period.value
    );

    const pages = {
        overview,
        learning,
        development,
        calendar,
        backlog,
        reports,
        settings
    };

    pageTitle.textContent = titles[currentPage];

    const start = data.learning.start_date;

    notice.textContent = view.today < start

        ? `Learning begins on ${start}.`

        : `Selected period: ${view.range.start} to ${view.range.end}`;

    if (["reports", "settings"].includes(currentPage)) {
        period.disabled = true;
    } else {
        period.disabled = false;
    }

    content.innerHTML = pages[currentPage](view);
}


async function refresh() {

    const button = document.querySelector("#refresh");

    button.disabled = true;

    try {

        data = await loadData();

        document.querySelector("#last-updated")
            .textContent =
                `Analytics as of: ${data.analytics.as_of_date}`;

        render();

    } catch (error) {

        notice.textContent = "Unable to load dashboard data.";

        content.innerHTML = `
            <p class="error">${e(error.message)}</p>

            <p>Run the HTTP server from the repository root
               and open /web/ in your browser.</p>
        `;

    } finally {

        button.disabled = false;
    }
}


document.querySelectorAll("[data-page]").forEach(button => {

    button.addEventListener("click", () => {

        currentPage = button.dataset.page;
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


refresh();
