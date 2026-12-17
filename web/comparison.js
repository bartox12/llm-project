"use strict";

(() => {
    const view = $("comparison-view");
    const sourcePicker = $("comparison-source");
    const eventPicker = $("comparison-event");
    const metricPicker = $("comparison-metric");
    const status = $("comparison-status");
    const results = $("comparison-results");
    const colors = ["#206559", "#3b58a3", "#9d5423", "#843b72"];
    const percent = share => `${Math.round(share * 100)}%`;
    const format = value => value.toLocaleString("en", { maximumFractionDigits: 2 });
    let data = null, request = 0;

    function draw(cells, metric, levels, tickLabel) {
        const canvas = $("comparison-chart");
        const width = canvas.clientWidth;
        const height = canvas.clientHeight;
        if (!width || !height) return;
        const scale = window.devicePixelRatio || 1;
        canvas.width = width * scale;
        canvas.height = height * scale;
        const ctx = canvas.getContext("2d");
        ctx.scale(scale, scale);

        const values = cells.flatMap(cell => cell.points).filter(point => point.value != null);
        const minimum = Math.min(...values.map(point => point.min));
        const maximum = Math.max(...values.map(point => point.max));
        if (!values.length) {
            ctx.fillText("No values for this metric.", 12, 24);
            return;
        }
        const pad = (maximum - minimum) * 0.1 || 1;
        const low = minimum - pad;
        const high = maximum + pad;
        const left = 64, right = width - 18, top = 14, bottom = height - 31;
        const x = level => left + (level - levels[0]) / (levels.at(-1) - levels[0]) * (right - left);
        const y = value => bottom - (value - low) / (high - low) * (bottom - top);
        ctx.font = "12px system-ui";
        for (let tick = 0; tick <= 4; tick++) {
            const value = low + (high - low) * tick / 4;
            const line = y(value);
            ctx.strokeStyle = "#d9e3dd";
            ctx.beginPath();
            ctx.moveTo(left, line);
            ctx.lineTo(right, line);
            ctx.stroke();
            ctx.fillStyle = "#46554f";
            ctx.textAlign = "right";
            ctx.fillText(format(value), left - 6, line + 4);
        }
        ctx.textAlign = "center";
        levels.filter(level => width > 440 || level !== 0.05).forEach(level => {
            ctx.fillText(tickLabel(level), x(level), height - 9);
        });
        cells.forEach((cell, index) => {
            const color = colors[index];
            ctx.strokeStyle = color;
            ctx.fillStyle = color;
            ctx.lineWidth = 2;
            if (index % 2) ctx.setLineDash([6, 4]);
            for (let i = 1; i < cell.points.length; i++) {
                const [previous, point] = cell.points.slice(i - 1, i + 1);
                if (previous.value == null || point.value == null) continue;
                ctx.beginPath();
                ctx.moveTo(x(previous.level), y(previous.value));
                ctx.lineTo(x(point.level), y(point.value));
                ctx.stroke();
            }
            ctx.setLineDash([]);
            for (const point of cell.points) {
                if (point.value == null) continue;
                const px = x(point.level) + (index - (cells.length - 1) / 2) * 4;
                ctx.beginPath();
                ctx.moveTo(px, y(point.min));
                ctx.lineTo(px, y(point.max));
                ctx.stroke();
                ctx.beginPath();
                ctx.arc(px, y(point.value), 4, 0, Math.PI * 2);
                ctx.fill();
            }
        });
        canvas.setAttribute("aria-label", `${data.metrics[metric]} by ${data.sizes ? "size" : "share"} and model`);
    }

    function render() {
        if (!data || view.hidden) return;
        const metric = metricPicker.value;
        const event = data.events[eventPicker.value];
        const levels = data.sizes || data.shares;
        const tickLabel = data.sizes ? String : percent;
        const cells = data.cells.filter(cell => cell.event === eventPicker.value).map(cell => ({
            ...cell,
            label: cell.arm ? `${cell.model} · ${cell.arm}` : cell.model,
            points: levels.map(level => {
                const rows = cell.rows.filter(row => (row.n_agents ?? row.share) === level);
                const values = rows.map(row => row[metric]).filter(Number.isFinite);
                return {
                    level, run: rows[0]?.run_id, rows,
                    value: values.length ? values.reduce((a, b) => a + b) / values.length : null,
                    min: Math.min(...values), max: Math.max(...values),
                };
            }),
        }));
        const done = cells.flatMap(cell => cell.points).filter(point => point.rows.length).length;
        const shared = data.source !== "local";
        const source = shared ? "Shared C3 pilot · summary only" : "Local C3 runs";
        const context = data.sizes ? "Market size in seats · 20% means 2, 3 or 4 insiders"
            : `${source} · ${done}/${cells.length * levels.length} share conditions complete`;
        status.textContent = `${context} · Seeds ${data.seeds.join(", ")} · Pre-news target ${event.target}`;
        $("comparison-legend").innerHTML = cells.map((cell, index) => {
            const fit = cell.threshold;
            const fitLabel = data.sizes ? "" : !fit ? " · C2 needs at least five shares"
                : fit.breakpoint === null ? ` · No break selected · ΔBIC ${format(fit.bic_gain)}`
                : ` · Pilot break at ${percent(fit.breakpoint)} · ΔBIC ${format(fit.bic_gain)}`;
            return `<li class="comparison-model-${index}">${escape(cell.label)}${fitLabel}</li>`;
        }).join("");
        $("comparison-head").innerHTML = `<tr><th scope="col">${data.sizes ? "Seats" : "Insiders"}</th>`
            + cells.map(cell => `<th scope="col">${escape(cell.label)}</th>`).join("") + "</tr>";
        $("comparison-rows").innerHTML = levels.map((level, index) => {
            const columns = cells.map(cell => {
                const point = cell.points[index];
                if (!point.rows.length) return "<td>Pending</td>";
                const values = point.rows
                    .map(row => `${row.seed} · ${Number.isFinite(row[metric]) ? format(row[metric]) : "—"}`)
                    .join(" / ");
                const mean = point.value === null ? "—" : format(point.value);
                const link = shared ? "" : `<a href="#runs?run=${encodeURIComponent(point.run)}"
                    aria-label="Open ${escape(cell.model)} run at ${percent(level)} insiders">Open run</a>`;
                return `<td><strong>${mean}</strong>
                    <div class="run-hint">${values}</div>${link}</td>`;
            }).join("");
            return `<tr><th scope="row">${tickLabel(level)}</th>${columns}</tr>`;
        }).join("");
        results.hidden = false;
        draw(cells, metric, levels, tickLabel);
    }

    async function load({ detail }) {
        const current = ++request;
        const selectedEvent = detail.event || eventPicker.value;
        const selectedMetric = detail.metric || metricPicker.value;
        sourcePicker.value = detail.view;
        const sizes = detail.view === "sizes";
        $("comparison-title").textContent = sizes ? "One insider or a fixed 20%?" : "Models across insider shares";
        $("comparison-description").hidden = sizes;
        $("sizes-description").hidden = !sizes;
        data = null;
        results.hidden = true;
        status.textContent = "Reading pilot data…";
        try {
            const endpoint = detail.view === "comparison" ? "model-comparison" : `model-comparison?source=${detail.view}`;
            const result = await api(endpoint);
            if (request !== current) return;
            data = result;
            eventPicker.replaceChildren(...Object.entries(data.events).map(([id, event]) => (
                new Option(event.label, id)
            )));
            metricPicker.replaceChildren(...Object.entries(data.metrics).map(([id, label]) => (
                new Option(label, id)
            )));
            eventPicker.value = Object.hasOwn(data.events, selectedEvent) ? selectedEvent : Object.keys(data.events)[0];
            metricPicker.value = Object.hasOwn(data.metrics, selectedMetric) ? selectedMetric : Object.keys(data.metrics)[0];
            render();
        } catch (error) {
            if (current === request) status.textContent = error.message;
        }
    }

    function selection() {
        const params = new URLSearchParams({ event: eventPicker.value, metric: metricPicker.value });
        return `#${sourcePicker.value}?${params}`;
    }

    document.addEventListener("open-comparison", load);
    sourcePicker.addEventListener("change", () => { location.hash = selection(); });
    for (const picker of [eventPicker, metricPicker]) {
        picker.addEventListener("change", () => {
            history.replaceState(null, "", selection());
            render();
        });
    }
    window.addEventListener("resize", render);
})();
