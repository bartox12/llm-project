"use strict";

(() => {
    const view = $("comparison-view");
    const eventPicker = $("comparison-event");
    const metricPicker = $("comparison-metric");
    const status = $("comparison-status");
    const results = $("comparison-results");
    const colors = ["#206559", "#3b58a3"];
    const percent = share => `${Math.round(share * 100)}%`;
    const format = value => value.toLocaleString("en", { maximumFractionDigits: 2 });
    let data = null;

    function draw(cells, metric) {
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
        const x = share => left + share / data.shares.at(-1) * (right - left);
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
        data.shares.filter(share => width > 440 || share !== 0.05).forEach(share => {
            ctx.fillText(percent(share), x(share), height - 9);
        });
        cells.forEach((cell, index) => {
            const color = colors[index];
            ctx.strokeStyle = color;
            ctx.fillStyle = color;
            ctx.lineWidth = 2;
            if (index) ctx.setLineDash([6, 4]);
            for (let i = 1; i < cell.points.length; i++) {
                const [previous, point] = cell.points.slice(i - 1, i + 1);
                if (previous.value == null || point.value == null) continue;
                ctx.beginPath();
                ctx.moveTo(x(previous.share), y(previous.value));
                ctx.lineTo(x(point.share), y(point.value));
                ctx.stroke();
            }
            ctx.setLineDash([]);
            for (const point of cell.points) {
                if (point.value == null) continue;
                const px = x(point.share) + (index ? 2 : -2);
                ctx.beginPath();
                ctx.moveTo(px, y(point.min));
                ctx.lineTo(px, y(point.max));
                ctx.stroke();
                ctx.beginPath();
                ctx.arc(px, y(point.value), 4, 0, Math.PI * 2);
                ctx.fill();
            }
        });
        canvas.setAttribute("aria-label", `${data.metrics[metric]} by share and model`);
    }

    function render() {
        if (!data || view.hidden) return;
        const metric = metricPicker.value;
        const event = data.events[eventPicker.value];
        const cells = data.cells.filter(cell => cell.event === eventPicker.value).map(cell => ({
            ...cell,
            points: data.shares.map(share => {
                const rows = cell.rows.filter(row => row.share === share);
                const values = rows.map(row => row[metric]).filter(Number.isFinite);
                return {
                    share, run: rows[0]?.run_id, rows,
                    value: values.length ? values.reduce((a, b) => a + b) / values.length : null,
                    min: Math.min(...values), max: Math.max(...values),
                };
            }),
        }));
        const done = cells.flatMap(cell => cell.points).filter(point => point.run).length;
        status.textContent = `${done}/${cells.length * data.shares.length} share conditions complete · `
            + `Seeds ${data.seeds.join(", ")} · Pre-news target ${event.target}`;
        $("comparison-legend").innerHTML = cells.map((cell, index) => {
            const fit = cell.threshold;
            const fitLabel = !fit ? "C2 needs at least five shares"
                : fit.breakpoint === null ? `No break selected · ΔBIC ${format(fit.bic_gain)}`
                : `Pilot break at ${percent(fit.breakpoint)} · ΔBIC ${format(fit.bic_gain)}`;
            return `<li class="comparison-model-${index}">${escape(cell.model)} · ${fitLabel}</li>`;
        }).join("");
        $("comparison-head").innerHTML = "<tr><th scope='col'>Insiders</th>"
            + cells.map(cell => `<th scope="col">${escape(cell.model)}</th>`).join("") + "</tr>";
        $("comparison-rows").innerHTML = data.shares.map((share, index) => {
            const columns = cells.map(cell => {
                const point = cell.points[index];
                if (!point.run) return "<td>Pending</td>";
                const values = point.rows
                    .map(row => `${row.seed} · ${Number.isFinite(row[metric]) ? format(row[metric]) : "—"}`)
                    .join(" / ");
                const mean = point.value === null ? "—" : format(point.value);
                return `<td><strong>${mean}</strong>
                    <div class="run-hint">${values}</div>
                    <button class="quiet-button" data-comparison-run="${escape(point.run)}"
                            aria-label="Open ${escape(cell.model)} run at ${percent(share)} insiders">Open run</button></td>`;
            }).join("");
            return `<tr><th scope="row">${percent(share)}</th>${columns}</tr>`;
        }).join("");
        results.hidden = false;
        draw(cells, metric);
    }

    async function load() {
        if (view.hidden) return;
        const selectedEvent = eventPicker.value;
        const selectedMetric = metricPicker.value;
        results.hidden = true;
        status.textContent = "Reading saved pilot runs…";
        try {
            data = await api("model-comparison");
            eventPicker.replaceChildren(...Object.entries(data.events).map(([id, event]) => (
                new Option(event.label, id)
            )));
            metricPicker.replaceChildren(...Object.entries(data.metrics).map(([id, label]) => (
                new Option(label, id)
            )));
            eventPicker.value = selectedEvent || Object.keys(data.events)[0];
            metricPicker.value = selectedMetric || Object.keys(data.metrics)[0];
            render();
        } catch (error) {
            status.textContent = error.message;
        }
    }

    $("show-comparison").addEventListener("click", load);
    $("refresh-runs").addEventListener("click", load);
    $("comparison-rows").addEventListener("click", event => {
        const button = event.target.closest("[data-comparison-run]");
        if (button) document.dispatchEvent(new CustomEvent("comparison-run-selected", {
            detail: button.dataset.comparisonRun,
        }));
    });
    eventPicker.addEventListener("change", render);
    metricPicker.addEventListener("change", render);
    window.addEventListener("resize", render);
})();
