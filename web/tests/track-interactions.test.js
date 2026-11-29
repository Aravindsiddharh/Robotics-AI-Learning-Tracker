
import test from "node:test";
import assert from "node:assert/strict";


// ==========================================================
// Independent dashboard fixture
// ==========================================================

function sampleData() {

    return {

        analytics: {
            as_of_date: "2000-01-01"
        },

        progress: {
            daily_records: []
        },

        commits: {
            commits: []
        },

        learning: {

            start_date: "2000-01-01",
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
// Simulated browser elements
// ==========================================================

function createElement(properties = {}) {

    return {

        innerHTML: "",
        textContent: "",
        value: "",
        disabled: false,
        checked: false,
        dataset: {},
        listeners: {},

        classList: {
            toggle() {}
        },

        addEventListener(event, callback) {

            this.listeners[event] = callback;
        },

        ...properties
    };
}


// ==========================================================
// Simulated dashboard environment
// ==========================================================

let importCounter = 0;


async function withDashboard(
    callback,
    fixture = sampleData()
) {

    const globalNames = [
        "document",
        "window",
        "localStorage",
        "fetch",
        "FormData"
    ];

    const originalGlobals = new Map(

        globalNames.map(name => [

            name,

            Object.getOwnPropertyDescriptor(
                globalThis,
                name
            )
        ])
    );

    const NativeFormData = globalThis.FormData;

    const data = structuredClone(fixture);

    const elements = new Map();

    const dynamicElements = new Map();

    const confirmationMessages = [];

    const windowListeners = {};

    let confirmationResult = true;

    let fetchCount = 0;

    let html = "";


    // Permanent dashboard elements.

    for (const selector of [
        "#content",
        "#notice",
        "#period",
        "#page-title",
        "#refresh",
        "#last-updated",
        "#theme-toggle"
    ]) {

        elements.set(
            selector,
            createElement()
        );
    }

    elements.get("#period").value = "all";


    // Remove dynamically rendered elements whenever
    // the application replaces the page content.

    Object.defineProperty(
        elements.get("#content"),
        "innerHTML",
        {
            configurable: true,

            get() {
                return html;
            },

            set(value) {

                html = String(value);

                dynamicElements.clear();
            }
        }
    );


    // Dashboard navigation.

    const navigation = [

        "overview",
        "learning",
        "manage",
        "development",
        "calendar",
        "backlog",
        "reports",
        "settings"

    ].map(page => createElement({

        dataset: { page }
    }));


    // Simulated HTML form.

    function createForm() {

        const defaultWeekdays = createElement({

            checked:
                /name="default_weekdays"[^>]*\bchecked\b/
                    .test(html)
        });

        const weekdays = Array.from(

            { length: 7 },

            (_, day) => createElement({

                value: String(day),

                checked: new RegExp(

                    `name="weekdays"\\s+value="${day}"[^>]*\\bchecked\\b`

                ).test(html)
            })
        );

        return createElement({

            formData: new NativeFormData(),

            querySelector(selector) {

                return selector ===
                    '[name="default_weekdays"]'

                    ? defaultWeekdays

                    : null;
            },

            querySelectorAll(selector) {

                return selector ===
                    '[name="weekdays"]'

                    ? weekdays

                    : [];
            }
        });
    }


    // Resolve only elements present in rendered HTML.

    function querySelector(selector) {

        if (elements.has(selector)) {

            return elements.get(selector);
        }

        if (!selector.startsWith("#")) {

            return null;
        }

        const id = selector.slice(1);

        if (!html.includes(`id="${id}"`)) {

            return null;
        }

        if (!dynamicElements.has(selector)) {

            const element =
                selector === "#track-editor-form"

                    ? createForm()

                    : createElement();

            dynamicElements.set(
                selector,
                element
            );
        }

        return dynamicElements.get(selector);
    }


    function querySelectorAll(selector) {

        if (selector === "[data-page]") {

            return navigation;
        }

        if (selector === "[data-edit-track]") {

            return Array.from(

                html.matchAll(
                    /data-edit-track="([^"]+)"/g
                ),

                match => {

                    const id = match[1];

                    const key = `edit:${id}`;

                    if (!dynamicElements.has(key)) {

                        dynamicElements.set(

                            key,

                            createElement({

                                dataset: {
                                    editTrack: id
                                }
                            })
                        );
                    }

                    return dynamicElements.get(key);
                }
            );
        }

        return [];
    }


    // Utility for temporarily replacing browser globals.

    function installGlobal(name, value) {

        Object.defineProperty(

            globalThis,

            name,

            {
                configurable: true,
                writable: true,
                value
            }
        );
    }


    try {

        installGlobal("document", {

            documentElement: {
                dataset: {}
            },

            querySelector,
            querySelectorAll
        });


        installGlobal("window", {

            scrollTo() {},

            confirm(message) {

                confirmationMessages.push(message);

                return confirmationResult;
            },

            addEventListener(event, callback) {

                windowListeners[event] = callback;
            }
        });


        installGlobal("localStorage", {

            getItem() {

                return "dark";
            },

            setItem() {}
        });


        installGlobal("fetch", async path => {

            fetchCount++;

            const key = path

                .split("/")

                .pop()

                .replace(".json", "");

            assert.ok(
                Object.hasOwn(data, key),
                `Unexpected data request: ${path}`
            );

            return {

                ok: true,

                json: async () =>

                    structuredClone(data[key])
            };
        });


        // Use real Node.js FormData values while
        // simulating construction from an HTML form.

        installGlobal(

            "FormData",

            class extends NativeFormData {

                constructor(form) {

                    super();

                    if (form?.formData) {

                        for (
                            const [key, value]
                            of form.formData.entries()
                        ) {

                            this.append(key, value);
                        }
                    }
                }
            }
        );


        // Initialize an independent application instance.

        await import(

            `../js/app.js?interaction=${++importCounter}`
        );

        await new Promise(resolve =>

            setImmediate(resolve)
        );


        assert.notEqual(

            elements.get("#notice").textContent,

            "Unable to load dashboard data."
        );

        assert.equal(

            elements.get("#refresh").disabled,

            false
        );


        // Test interaction helpers.

        const environment = {

            elements,

            data,

            confirmationMessages,

            windowListeners,

            getFetchCount() {

                return fetchCount;
            },

            getHTML() {

                return html;
            },

            getElement(selector) {

                return querySelector(selector);
            },

            setConfirmation(value) {

                confirmationResult = value;
            },

            navigate(page) {

                const button = navigation.find(

                    item => item.dataset.page === page
                );

                assert.ok(button);

                assert.equal(

                    typeof button.listeners.click,

                    "function"
                );

                button.listeners.click();

                return html;
            },

            click(selector) {

                const element = querySelector(selector);

                assert.ok(

                    element,

                    `Missing element: ${selector}`
                );

                assert.equal(

                    typeof element.listeners.click,

                    "function"
                );

                return element.listeners.click();
            },

            edit(trackId) {

                const button = querySelectorAll(
                    "[data-edit-track]"
                ).find(

                    element =>
                        element.dataset.editTrack === trackId
                );

                assert.ok(

                    button,

                    `Missing Edit button: ${trackId}`
                );

                assert.equal(

                    typeof button.listeners.click,

                    "function"
                );

                button.listeners.click();
            },

            filter(status) {

                const element = querySelector(
                    "#track-status-filter"
                );

                assert.ok(element);

                element.value = status;

                element.listeners.change({

                    target: element
                });
            },

            submit(values) {

                const form = querySelector(
                    "#track-editor-form"
                );

                assert.ok(form);

                form.formData = new NativeFormData();

                for (
                    const [key, value]
                    of Object.entries(values)
                ) {

                    if (Array.isArray(value)) {

                        for (const item of value) {

                            form.formData.append(
                                key,
                                String(item)
                            );
                        }

                    } else {

                        form.formData.set(
                            key,
                            String(value)
                        );
                    }
                }

                let prevented = false;

                form.listeners.submit({

                    preventDefault() {

                        prevented = true;
                    }
                });

                assert.equal(prevented, true);

                return html;
            }
        };


        await callback(environment);


    } finally {

        // Restore all original globals, even if
        // an assertion or application operation fails.

        for (const name of globalNames) {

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
// Form fixtures
// ==========================================================

function newTrackForm(changes = {}) {

    return {

        id: "rl",

        name: "Reinforcement Learning",

        minutes: "60",

        status: "backlog",

        default_weekdays: "yes",

        prerequisite: "ml",

        keywords:
            "reinforcement learning, q-learning",

        ...changes
    };
}


function editTrackForm(changes = {}) {

    return {

        id: "ml",

        name: "Machine Learning",

        minutes: "90",

        status: "active",

        default_weekdays: "yes",

        keywords:
            "machine learning, regression",

        ...changes
    };
}


function addSampleTrack(environment) {

    environment.navigate("manage");

    environment.click("#add-learning-track");

    environment.submit(newTrackForm());
}


function readPreview(environment) {

    const match = environment.getHTML().match(

        /<pre class="configuration-preview">([\s\S]*?)<\/pre>/
    );

    assert.ok(match, "Configuration preview is missing");

    const json = match[1]

        .replaceAll("&quot;", '"')

        .replaceAll("&#39;", "'")

        .replaceAll("&lt;", "<")

        .replaceAll("&gt;", ">")

        .replaceAll("&amp;", "&");

    return JSON.parse(json);
}


// ==========================================================
// Navigation and filtering
// ==========================================================

test("Manage Tracks page opens from navigation", async () => {

    await withDashboard(async env => {

        const html = env.navigate("manage");

        assert.ok(
            html.includes("Configuration workspace")
        );

        assert.ok(
            html.includes("Learning tracks (3)")
        );

        assert.equal(

            env.elements.get("#page-title").textContent,

            "Manage Tracks"
        );
    });
});


test("Manage Tracks disables date range filtering", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        assert.equal(
            env.elements.get("#period").disabled,
            true
        );

        env.navigate("learning");

        assert.equal(
            env.elements.get("#period").disabled,
            false
        );
    });
});


test("Management status filter displays matching tracks", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.filter("blocked");

        assert.ok(
            env.getHTML().includes('data-track-id="dl"')
        );

        assert.ok(
            !env.getHTML().includes('data-track-id="ml"')
        );

        assert.ok(
            env.getHTML().includes("Learning tracks (1)")
        );
    });
});


test("Management filter displays empty results", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.filter("archived");

        assert.ok(

            env.getHTML().includes(
                "No matching learning tracks."
            )
        );
    });
});


// ==========================================================
// Add and edit interactions
// ==========================================================

test("Add Track button opens creation form", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        assert.ok(
            env.getHTML().includes("Add learning track")
        );

        assert.ok(
            env.getElement("#track-editor-form")
        );
    });
});


test("Add form creates a new draft track", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        assert.ok(
            env.getHTML().includes('data-track-id="rl"')
        );

        assert.ok(
            env.getHTML().includes("Learning tracks (4)")
        );

        assert.ok(

            env.getHTML().includes(
                "Unsaved configuration changes"
            )
        );
    });
});


test("Edit button opens existing track form", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.edit("ml");

        assert.ok(

            env.getHTML().includes(
                'value="Machine Learning"'
            )
        );

        assert.ok(
            env.getHTML().includes("readonly required")
        );
    });
});


test("Edit form updates duration and lifecycle status", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.edit("ml");

        env.submit(

            editTrackForm({
                status: "paused"
            })
        );

        const html = env.navigate("learning");

        assert.ok(html.includes("90 min/session"));

        assert.ok(

            html.includes(
                '<span class="status">paused</span>'
            )
        );
    });
});


test("Default schedule disables custom weekday inputs", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        const form = env.getElement(
            "#track-editor-form"
        );

        const weekdays = form.querySelectorAll(
            '[name="weekdays"]'
        );

        const defaultInput = form.querySelector(
            '[name="default_weekdays"]'
        );

        assert.equal(defaultInput.checked, true);

        assert.ok(
            weekdays.every(input => input.disabled)
        );

        defaultInput.checked = false;

        defaultInput.listeners.change();

        assert.ok(
            weekdays.every(input => !input.disabled)
        );
    });
});


// ==========================================================
// Validation and cancellation
// ==========================================================

test("Duplicate track submission displays an error", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        env.submit(newTrackForm({ id: "ml" }));

        const error = env.getElement(
            "#track-editor-error"
        );

        assert.ok(error.textContent.length > 0);

        assert.ok(
            env.getElement("#track-editor-form")
        );
    });
});


test("Reserved track submission displays an error", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        env.submit(newTrackForm({ id: "rest" }));

        assert.ok(

            env.getElement(
                "#track-editor-error"
            ).textContent.length > 0
        );
    });
});


test("Circular dependency submission is rejected", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.edit("ml");

        env.submit(

            editTrackForm({
                prerequisite: "dl"
            })
        );

        assert.ok(

            env.getElement(
                "#track-editor-error"
            ).textContent.length > 0
        );
    });
});


test("Invalid submission preserves the open form", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        const originalForm = env.getElement(
            "#track-editor-form"
        );

        env.submit(

            newTrackForm({
                minutes: "-10"
            })
        );

        assert.equal(

            env.getElement("#track-editor-form"),

            originalForm
        );

        assert.equal(

            originalForm.formData.get("name"),

            "Reinforcement Learning"
        );
    });
});


test("Cancel closes form without modifying draft", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        env.click("#cancel-track-editor");

        assert.ok(

            env.getHTML().includes(
                "No pending configuration changes"
            )
        );

        assert.ok(

            env.getHTML().includes(
                "Learning tracks (3)"
            )
        );
    });
});


// ==========================================================
// Preview and reset interactions
// ==========================================================

test("Configuration preview displays proposed JSON", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        env.click("#preview-configuration");

        const config = readPreview(env);

        assert.equal(config.tracks.length, 4);

        assert.ok(

            config.tracks.some(
                track => track.id === "rl"
            )
        );
    });
});


test("Configuration preview can be hidden", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#preview-configuration");

        assert.ok(

            env.getHTML().includes(
                'class="configuration-preview"'
            )
        );

        env.click("#preview-configuration");

        assert.ok(

            !env.getHTML().includes(
                'class="configuration-preview"'
            )
        );
    });
});


test("Cancelled reset preserves draft changes", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        env.setConfirmation(false);

        env.click("#reset-configuration");

        assert.ok(

            env.getHTML().includes(
                'data-track-id="rl"'
            )
        );

        assert.equal(
            env.confirmationMessages.length,
            1
        );
    });
});


test("Confirmed reset restores original configuration", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        env.setConfirmation(true);

        env.click("#reset-configuration");

        assert.ok(

            env.getHTML().includes(
                "Learning tracks (3)"
            )
        );

        assert.ok(

            !env.getHTML().includes(
                'data-track-id="rl"'
            )
        );
    });
});


// ==========================================================
// Cross-page synchronization
// ==========================================================

test("New draft track appears across dashboard pages", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        assert.ok(

            env.navigate("learning").includes(
                "Reinforcement Learning"
            )
        );

        assert.ok(

            env.navigate("backlog").includes(
                "Reinforcement Learning"
            )
        );

        assert.ok(

            env.navigate("manage").includes(
                'data-track-id="rl"'
            )
        );
    });
});


test("Settings separates original and draft configuration", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        const html = env.navigate("settings");

        assert.ok(

            html.includes(
                "Original learning configuration"
            )
        );

        assert.ok(

            html.includes(
                "Draft learning configuration"
            )
        );

        assert.equal(

            env.data.learning.tracks.length,

            3
        );
    });
});


test("Other pages display draft preview warning", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        env.navigate("overview");

        assert.ok(

            env.elements.get("#notice")

                .textContent.includes(
                    "Draft preview active"
                )
        );
    });
});


test("Reset removes draft preview warning", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        env.click("#reset-configuration");

        env.navigate("overview");

        assert.ok(

            !env.elements.get("#notice")

                .textContent.includes(
                    "Draft preview active"
                )
        );
    });
});


// ==========================================================
// Draft protection
// ==========================================================

test("Refresh cancellation preserves draft configuration", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        const previousFetchCount =
            env.getFetchCount();

        env.setConfirmation(false);

        await env.click("#refresh");

        assert.equal(

            env.getFetchCount(),

            previousFetchCount
        );

        assert.ok(

            env.getHTML().includes(
                'data-track-id="rl"'
            )
        );
    });
});


test("Confirmed refresh reloads original configuration", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        env.setConfirmation(true);

        await env.click("#refresh");

        assert.ok(

            env.getHTML().includes(
                "Learning tracks (3)"
            )
        );

        assert.ok(

            !env.getHTML().includes(
                'data-track-id="rl"'
            )
        );
    });
});


test("Navigation cancellation preserves open form", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        env.setConfirmation(false);

        env.navigate("overview");

        assert.ok(

            env.getElement("#track-editor-form")
        );

        assert.equal(

            env.elements.get("#page-title").textContent,

            "Manage Tracks"
        );
    });
});


test("Confirmed navigation discards open form", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        env.click("#add-learning-track");

        env.setConfirmation(true);

        env.navigate("overview");

        assert.equal(

            env.elements.get("#page-title").textContent,

            "Overview"
        );

        env.navigate("manage");

        assert.equal(

            env.getElement("#track-editor-form"),

            null
        );
    });
});


test("Pending draft requests browser unload protection", async () => {

    await withDashboard(async env => {

        addSampleTrack(env);

        let prevented = false;

        const event = {

            returnValue: undefined,

            preventDefault() {

                prevented = true;
            }
        };

        env.windowListeners.beforeunload(event);

        assert.equal(prevented, true);

        assert.equal(event.returnValue, true);
    });
});


test("Clean configuration does not prevent browser unload", async () => {

    await withDashboard(async env => {

        env.navigate("manage");

        let prevented = false;

        env.windowListeners.beforeunload({

            preventDefault() {

                prevented = true;
            }
        });

        assert.equal(prevented, false);
    });
});


// ==========================================================
// Keyword preservation
// ==========================================================

test("Editing preserves unchanged keywords containing commas", async () => {

    const fixture = sampleData();

    fixture.learning.tracks[0].keywords = [

        "robotics, navigation",

        "regression"
    ];

    await withDashboard(async env => {

        env.navigate("manage");

        env.edit("ml");

        env.submit(

            editTrackForm({

                keywords:
                    "robotics, navigation, regression"
            })
        );

        env.click("#preview-configuration");

        const config = readPreview(env);

        const track = config.tracks.find(

            item => item.id === "ml"
        );

        assert.deepEqual(

            track.keywords,

            ["robotics, navigation", "regression"]
        );

        assert.equal(track.minutes, 90);

    }, fixture);
});
