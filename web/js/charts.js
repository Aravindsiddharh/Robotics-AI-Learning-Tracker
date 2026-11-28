
export function escapeHTML(value) {

    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}


export function barChart(rows, series) {

    if (!rows.length) {

        return `
            <div class="empty">
                No activity recorded for this period.
            </div>
        `;
    }

    const width = Math.max(640, rows.length * 42);
    const height = 250;

    const left = 48;
    const right = 16;
    const top = 20;
    const bottom = 40;

    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;

    const maximum = Math.max(
        1,
        ...rows.flatMap(
            row => series.map(
                s => Number(row[s.key]) || 0
            )
        )
    );

    const groupWidth = plotWidth / rows.length;

    const barWidth = Math.min(
        24,
        groupWidth / (series.length + 1)
    );

    const colors = [
        "var(--primary)",
        "var(--success)",
        "var(--warning)"
    ];

    let svg = `
        <svg viewBox="0 0 ${width} ${height}"
             role="img"
             aria-label="Activity bar chart">
    `;

    for (let i = 0; i <= 4; i++) {

        const value = maximum * i / 4;

        const y = top + plotHeight -
            (value / maximum) * plotHeight;

        svg += `
            <line x1="${left}" y1="${y}"
                  x2="${width - right}" y2="${y}"
                  stroke="var(--border)" />

            <text x="${left - 8}" y="${y + 4}"
                  text-anchor="end"
                  font-size="10"
                  fill="var(--muted)">
                ${Number(value.toFixed(1))}
            </text>
        `;
    }

    rows.forEach((row, index) => {

        const center =
            left + groupWidth * (index + 0.5);

        series.forEach((s, seriesIndex) => {

            if (row[s.key] == null) {
                return;
            }

            const value = Number(row[s.key]) || 0;

            const h =
                (value / maximum) * plotHeight;

            const x = center -
                (series.length * barWidth) / 2 +
                seriesIndex * barWidth;

            const y = top + plotHeight - h;

            svg += `
                <rect x="${x}" y="${y}"
                      width="${Math.max(1, barWidth - 2)}"
                      height="${h}"
                      rx="3"
                      fill="${colors[seriesIndex % colors.length]}">
                    <title>
                        ${escapeHTML(row.label)}:
                        ${escapeHTML(s.label)} ${value}
                    </title>
                </rect>
            `;
        });

        const interval = Math.max(
            1,
            Math.ceil(rows.length / 15)
        );

        if (index % interval === 0) {

            svg += `
                <text x="${center}"
                      y="${height - 15}"
                      text-anchor="middle"
                      font-size="10"
                      fill="var(--muted)">
                    ${escapeHTML(row.label)}
                </text>
            `;
        }
    });

    svg += "</svg>";

    const legend = series.map((s, index) => `
        <span>
            <span style="color:${colors[index % colors.length]}">
                ●
            </span>
            ${escapeHTML(s.label)}
        </span>
    `).join("");

    return `
        <div class="chart">${svg}</div>
        <div class="chart-legend">${legend}</div>
    `;
}
