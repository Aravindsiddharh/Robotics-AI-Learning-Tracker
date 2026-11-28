
import test from "node:test";
import assert from "node:assert/strict";

import {
    escapeHTML,
    barChart
} from "../js/charts.js";


// ==========================================================
// HTML SAFETY TEST
// ==========================================================

test("HTML special characters are safely escaped", () => {

    const unsafe = '<script>"test"&\'</script>';

    const result = escapeHTML(unsafe);

    assert.equal(
        result,
        "&lt;script&gt;&quot;test&quot;&amp;&#39;&lt;/script&gt;"
    );

    assert.equal(
        escapeHTML(null), ""
    );

});


// ==========================================================
// EMPTY CHART TEST
// ==========================================================

test("Empty chart displays a safe placeholder", () => {

    const result = barChart([], [

        {
            key: "planned",
            label: "Planned"
        }

    ]);

    assert.ok(
        result.includes(
            "No activity recorded for this period."
        )
    );

    assert.ok(
        !result.includes("<svg")
    );

});


// ==========================================================
// NONEMPTY CHART TEST
// ==========================================================

test("SVG chart correctly renders sample study records", () => {

    const rows = [

        {
            label: "Dec 01",
            planned: 8,
            actual: 7
        },

        {
            label: "Dec 02",
            planned: 8,
            actual: null
        },

        {
            label: "Dec 03",
            planned: 4,
            actual: 3
        }

    ];

    const series = [

        {
            key: "planned",
            label: "Planned"
        },

        {
            key: "actual",
            label: "Actual"
        }

    ];

    const result = barChart(rows, series);

    assert.ok(result.includes("<svg"));

    assert.ok(result.includes("</svg>"));

    assert.ok(result.includes("Dec 01"));

    assert.ok(result.includes("Planned"));

    assert.ok(result.includes("Actual"));

    const bars = result.match(/<rect\b/g) || [];

    // Six possible bars minus one missing actual value.
    assert.equal(bars.length, 5);

    assert.ok(!result.includes("NaN"));

    assert.ok(!result.includes("Infinity"));

});
