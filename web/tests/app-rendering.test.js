
import test from "node:test";
import assert from "node:assert/strict";


// ==========================================================
// Minimal simulated browser element
// ==========================================================

function createElement() {

    return {

        innerHTML: "",
        textContent: "",
        value: "all",
        disabled: false,
        dataset: {},

        listeners: {},

        classList: {
            toggle() {}
        },

        addEventListener(event, callback) {

            this.listeners[event] = callback;

        }
    };
}


// ==========================================================
// Independent dashboard fixture
// ==========================================================

function sampleData() {

    return {

        analytics: {
            as_of_date: "2026-12-01"
        },

        progress: {

            daily_records: [

                {
                    date: "2026-12-01",
                    issue_number: 100,
                    state: "open",
                    completed_tasks: 0,
                    pending_tasks: 1,
                    total_tasks: 1,
                    planned_minutes: 60,
                    actual_minutes: null,

                    tasks: [
                        {
                            description:
                                "Machine Learning — 60 min",
                            completed: false,
                            planned_minutes: 60,
                            track_id: "ml"
                        }
                    ]
                }
            ]
        },

        commits: {
            commits: []
        },

        learning: {

            start_date: "2026-12-01",
            timezone: "Asia/Kolkata",

            tracks: [

                {
                    id: "ml",
                    name: "Machine Learning",
                    status: "active",
                    minutes: 60
                },

                {
                    id: "dl",
                    name: "Deep Learning",
                    status: "blocked",
                    prerequisite: "ml",
                    minutes: 60
                },

                {
                    id: "cv",
                    name: "Computer Vision",
                    status: "backlog",
                    minutes: 60
                }
            ]
        },

        repositories: {
            owner: "example",
            repositories: []
        }
    };
}


// ==========================================================
// Application test environment
// ==========================================================

let importCounter = 0;


async function withDashboard(callback) {

    const originalGlobals = new Map();

    const globals = [
        "document",
        "window",
        "localStorage",
        "fetch"
    ];

    for (const name of globals) {

        originalGlobals.set(
            name,
            Object.getOwnPropertyDescriptor(
                globalThis,
                name
            )
        );
    }

    const elements = new Map();

    const navigation = [
        "overview",
        "learning",
        "development",
        "calendar",
        "backlog",
        "reports",
        "settings"
    ].map(page => {

        const element = createElement();

        element.dataset.page = page;

        return element;
    });

    const data = sampleData();

    // Use a date that is always within the test range.

    data.learning.start_date = "2000-01-01";

    data.progress.daily_records[0].date =
        "2000-01-01";

    try {

        Object.defineProperty(
            globalThis,
            "document",
            {
                configurable: true,

                value: {

                    documentElement: {
                        dataset: {}
                    },

                    querySelector(selector) {

                        if (!elements.has(selector)) {

                            elements.set(
                                selector,
                                createElement()
                            );

                        }

                        return elements.get(selector);
                    },

                    querySelectorAll(selector) {

                        return selector === "[data-page]"
                            ? navigation
                            : [];
                    }
                }
            }
        );

        Object.defineProperty(
            globalThis,
            "window",
            {
                configurable: true,
                value: {
                    scrollTo() {}
                }
            }
        );

        Object.defineProperty(
            globalThis,
            "localStorage",
            {
                configurable: true,
                value: {
                    getItem() {
                        return "dark";
                    },
                    setItem() {}
                }
            }
        );

        Object.defineProperty(
            globalThis,
            "fetch",
            {
                configurable: true,

                value: async path => {

                    const key = path
                        .split("/")
                        .pop()
                        .replace(".json", "");

                    return {
                        ok: true,

                        json: async () =>
                            structuredClone(data[key])
                    };
                }
            }
        );

        // Import a fresh application instance per test.

        await import(
            `../js/app.js?test=${++importCounter}`
        );

        // Allow the application's initial refresh
        // and JSON loading to finish.

        await new Promise(resolve =>
            setImmediate(resolve)
        );

        const notice = elements.get("#notice");

        assert.notEqual(
            notice.textContent,
            "Unable to load dashboard data."
        );

        assert.equal(
            elements.get("#refresh").disabled,
            false
        );

        await callback({
            elements,
            navigation
        });

    } finally {

        for (const name of globals) {

            const descriptor =
                originalGlobals.get(name);

            if (descriptor) {

                Object.defineProperty(
                    globalThis,
                    name,
                    descriptor
                );

            } else {

                delete globalThis[name];

            }
        }
    }
}


// ==========================================================
// Navigation helper
// ==========================================================

function navigate(environment, page) {

    const button = environment.navigation.find(
        item => item.dataset.page === page
    );

    assert.ok(button);

    assert.equal(
        typeof button.listeners.click,
        "function"
    );

    button.listeners.click();

    return environment.elements
        .get("#content")
        .innerHTML;
}


// ==========================================================
// Rendering regression tests
// ==========================================================

test("Application renders the initial Overview page", async () => {

    await withDashboard(async environment => {

        const html = environment.elements
            .get("#content")
            .innerHTML;

        assert.equal(typeof html, "string");

        assert.ok(
            html.includes("Task completion")
        );

        assert.ok(
            html.includes("Study performance")
        );

    });

});


test("Backlog page returns HTML content", async () => {

    await withDashboard(async environment => {

        const html = navigate(
            environment,
            "backlog"
        );

        assert.equal(typeof html, "string");

        assert.ok(html.length > 0);

        assert.notEqual(html, "undefined");

    });

});


test("Backlog renders both required panels", async () => {

    await withDashboard(async environment => {

        const html = navigate(
            environment,
            "backlog"
        );

        assert.ok(
            html.includes("Pending tasks (1)")
        );

        assert.ok(
            html.includes("Upcoming learning tracks")
        );

    });

});


test("Backlog renders pending task descriptions", async () => {

    await withDashboard(async environment => {

        const html = navigate(
            environment,
            "backlog"
        );

        assert.ok(
            html.includes("Machine Learning — 60 min")
        );

        assert.ok(
            html.includes("/issues/100")
        );

    });

});


test("Backlog renders blocked and upcoming tracks", async () => {

    await withDashboard(async environment => {

        const html = navigate(
            environment,
            "backlog"
        );

        assert.ok(html.includes("Deep Learning"));

        assert.ok(html.includes("Computer Vision"));

        assert.ok(html.includes("blocked"));

        assert.ok(html.includes("backlog"));

    });

});


test("Learning Tracks page renders shared statuses", async () => {

    await withDashboard(async environment => {

        const html = navigate(
            environment,
            "learning"
        );

        assert.ok(
            html.includes("Learning track performance")
        );

        assert.ok(html.includes("Machine Learning"));

        assert.ok(html.includes("Deep Learning"));

        assert.ok(html.includes("Computer Vision"));

        assert.ok(
            html.includes(
                '<span class="status">active</span>'
            )
        );

        assert.ok(
            html.includes(
                '<span class="status">blocked</span>'
            )
        );

        assert.ok(
            html.includes(
                '<span class="status">backlog</span>'
            )
        );

    });

});


test("Every dashboard page returns valid content", async () => {

    await withDashboard(async environment => {

        for (const page of [
            "overview",
            "learning",
            "development",
            "calendar",
            "backlog",
            "reports",
            "settings"
        ]) {

            const html = navigate(
                environment,
                page
            );

            assert.equal(
                typeof html,
                "string",
                `${page} must return HTML`
            );

            assert.ok(
                html.trim().length > 0,
                `${page} must not be empty`
            );

            assert.notEqual(
                html,
                "undefined"
            );

        }
    });

});
