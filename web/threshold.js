"use strict";

(() => {
    const picker = $("threshold-run-picker");
    const runCount = $("threshold-run-count");
    const status = $("threshold-status");
    const compareButton = $("analyze-threshold");
    const exampleButton = $("show-threshold-example");
    const panel = $("threshold-result");
    const percent = value => `${(value * 100).toFixed(1)}%`;
    const selected = () => [...picker.querySelectorAll("input:checked")];
    let busy = false;

    function updateSelection() {
        const checked = selected();
        const shares = new Set(checked.map(input => input.dataset.share)).size;
        compareButton.disabled = busy || shares < 5;
        runCount.textContent = `${checked.length} selected · ${shares} share levels · 5 required`;
    }

    function fillPicker(runs) {
        const previous = new Set(selected().map(input => input.value));
        const eligible = runs.filter(run => run.kind === "episode-run" && Number.isFinite(run.insider_share))
            .map(run => ({ ...run, share: run.n_insiders == null ? run.insider_share : run.n_insiders / run.n_agents }));
        picker.innerHTML = eligible.map(run => `<label class="threshold-run-option">
            <input type="checkbox" value="${escape(run.id)}" data-share="${escape(run.share)}"
                ${previous.has(run.id) ? "checked" : ""}>
            <span>
                <strong>${escape(run.scenario_id)} · ${escape(run.n_agents ?? "—")} seats · ${percent(run.share)} insiders</strong>
                <span class="threshold-run-context run-hint">${escape(
                    [run.agents, run.observation, run.price_mode, run.id].filter(Boolean).join(" · ")
                )}</span>
            </span>
        </label>`).join("") || '<p class="run-hint">No saved CLI runs found.</p>';
        updateSelection();
    }

    function render({ source, result, chart_png: chart }) {
        const synthetic = source.kind === "synthetic";
        const breakpoint = result.breakpoint;
        $("threshold-source").textContent = synthetic
            ? `Synthetic example · Known break at ${percent(source.planted_breakpoint)}`
            : `Saved runs · ${source.runs.length} inputs`;
        $("threshold-source").dataset.source = source.kind;
        $("threshold-break").textContent = breakpoint === null ? "—" : percent(breakpoint);
        $("threshold-interval").textContent = breakpoint === null
            ? "No breakpoint selected"
            : `95% paired bootstrap · ${result.bootstrap_interval.map(percent).join("–")}`;
        $("threshold-bic").textContent = result.bic_gain.toFixed(2);
        $("threshold-bic-rule").textContent = `Select a break at ${result.minimum_bic_gain} or higher`;
        $("threshold-blocks").textContent = Object.values(result.blocks_by_scenario)
            .reduce((sum, count) => sum + count, 0);
        const dropped = result.dropped_blocks ? ` · ${result.dropped_blocks} unmatched` : "";
        $("threshold-count-context").textContent = `${result.shares.length} tested shares${dropped}`;
        $("threshold-chart").src = `data:image/png;base64,${chart}`;
        $("threshold-next-shares").textContent = result.extra_shares.length
            ? `Nearby shares to test · ${result.extra_shares.map(percent).join(", ")}` : "";
        const smooth = result.smooth_degree === 1 ? "Linear" : "Quadratic";
        $("threshold-model-rows").innerHTML = `
            <tr><th scope="row">Smooth (${smooth.toLowerCase()})</th><td>${result.smooth_bic.toFixed(2)}</td></tr>
            <tr><th scope="row">Segmented</th><td>${result.segmented_bic.toFixed(2)}</td></tr>`;
        $("threshold-mean-rows").innerHTML = result.shares.map((share, index) => (
            `<tr><th scope="row">${percent(share)}</th><td>$${money(result.mean_control_value[index])}</td></tr>`
        )).join("");
        panel.hidden = false;
    }

    async function compare(body) {
        busy = true;
        exampleButton.disabled = true;
        updateSelection();
        panel.hidden = true;
        status.textContent = "Fitting both regressions…";
        try {
            render(await api("run-threshold", body));
            status.textContent = "";
        } catch (error) {
            status.textContent = error.message;
        } finally {
            busy = false;
            exampleButton.disabled = false;
            updateSelection();
        }
    }

    document.addEventListener("saved-runs-loaded", event => fillPicker(event.detail));
    picker.addEventListener("change", updateSelection);
    exampleButton.addEventListener("click", () => compare({ synthetic: true }));
    compareButton.addEventListener("click", () => compare({ runs: selected().map(input => input.value) }));
})();
