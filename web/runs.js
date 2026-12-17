"use strict";

(() => {
    const runsView = $("runs-view");
    const workbenchView = $("workbench-view");
    const runPicker = $("saved-run");
    const episodePicker = $("saved-episode");
    const portfolioRows = $("portfolio-rows");
    const agentDetail = $("agent-detail-row");
    const episodeView = $("episode-view");
    const results = $("run-results");
    const status = $("runs-status");
    let runs = [], summary = null, request = 0, expandedAgent = null;

    const usd = value => value == null ? "—" : `$${money(value)}`;
    const percent = value => value == null ? "—" : `${(value * 100).toFixed(2)}%`;
    const signed = (value, format) => value == null ? "—"
        : `${value > 0 ? "+" : value < 0 ? "−" : ""}${format(Math.abs(value))}`;
    const tone = value => value > 0 ? "gain" : value < 0 ? "loss" : "";
    const percentagePoints = value => `${(value * 100).toFixed(2)} pp`;
    const settlementLabel = index => index ? `After round ${index}` : "Start";
    const runKind = run => run.kind === "exploratory-workbench" ? "Workbench session" : "CLI run";
    function marketSize(run) {
        const seats = run.n_agents == null ? "" : `${run.n_agents} seats`;
        if (run.kind === "exploratory-workbench") return seats;
        const insiders = run.n_insiders == null ? `${percent(run.insider_share)} insiders`
            : `${run.n_insiders} insider${run.n_insiders === 1 ? "" : "s"} (${percent(run.n_insiders / run.n_agents)})`;
        return [seats, insiders].filter(Boolean).join(" · ");
    }
    const dateLabel = value => value && !Number.isNaN(Date.parse(value))
        ? new Date(value).toLocaleString() : "";
    const orderColors = { buy: "#2c6eae", sell: "#a03c32" };

    function showView(showRuns) {
        workbenchView.hidden = showRuns;
        runsView.hidden = !showRuns;
        $("show-workbench").setAttribute("aria-pressed", String(!showRuns));
        $("show-runs").setAttribute("aria-pressed", String(showRuns));
    }

    function showAnalysis(selected) {
        const panels = { episodes: "episode-view", comparison: "comparison-view", threshold: "threshold-view" };
        for (const [view, id] of Object.entries(panels)) {
            $(id).hidden = view !== selected;
            $(`show-${view}`).setAttribute("aria-pressed", String(view === selected));
        }
        if (selected === "episodes") redrawCharts();
    }

    async function refreshRuns(targetRun = null) {
        const current = ++request;
        const previous = targetRun || runPicker.value;
        results.hidden = true;
        runPicker.disabled = true;
        status.textContent = "Loading saved runs…";
        try {
            const response = await api("runs");
            if (current !== request) return;
            runs = response.runs;
            document.dispatchEvent(new CustomEvent("saved-runs-loaded", { detail: runs }));
            runPicker.innerHTML = runs.map(run => {
                const sessionId = run.kind === "exploratory-workbench"
                    ? run.id.split("/").at(-1).replace(/^workbench-/, "") : "";
                const label = [run.scenario_id || run.id, marketSize(run), runKind(run), sessionId, dateLabel(run.started_at)]
                    .filter(Boolean).join(" · ");
                return `<option value="${escape(run.id)}">${escape(label)}</option>`;
            }).join("");
            runPicker.disabled = !runs.length;
            const found = runs.some(run => run.id === previous);
            runPicker.value = found ? previous : runs[0]?.id || "";
            if (targetRun && !found) {
                runPicker.value = "";
                $("run-context").textContent = "";
                status.textContent = "This source run is unavailable locally. Open the shared pilot for summary metrics.";
            } else if (!episodeView.hidden) await loadRun();
        }
        catch (error) {
            if (current === request) status.textContent = error.message;
        }
    }

    async function loadRun() {
        const current = ++request;
        const run = runs.find(item => item.id === runPicker.value);
        results.hidden = true;
        summary = null;
        $("run-context").textContent = "";
        if (!run) {
            status.textContent = "No saved runs found in the outputs directory.";
            return;
        }
        const workbench = run.kind === "exploratory-workbench";
        $("run-context").textContent = `${marketSize(run)} · ${run.id}`;
        status.textContent = "Calculating episode metrics…";
        try {
            const data = await api(`run-metrics?run=${encodeURIComponent(run.id)}`);
            if (current !== request) return;
            summary = data;
            if (!data.episodes.length) {
                status.textContent = "This run has no complete episodes to summarize yet.";
                return;
            }
            status.textContent = `${data.episodes.length} of ${data.expected_episodes} episodes complete`;
            $("control-value-label").textContent = workbench ? "Basic portfolios" : "Control portfolios";
            $("control-column").textContent = workbench ? "Mean basic value" : "Mean control value";
            $("episode-comparison").hidden = data.episodes.length < 2;
            $("episode-picker").hidden = data.episodes.length < 2;
            $("episode-rows").innerHTML = data.episodes.map(episode => `<tr>
                <th scope="row">${escape(episode.episode + 1)}</th>
                <td>${usd(episode.control_mean_final_value)}</td>
                <td>${usd(episode.insider_mean_final_value)}</td>
                <td>${percent(episode.max_drawdown)}</td>
                <td>${signed(episode.news_round_return, percent)}</td>
            </tr>`).join("");
            episodePicker.innerHTML = data.episodes.map(episode => (
                `<option value="${escape(episode.episode)}">Episode ${escape(episode.episode + 1)}</option>`
            )).join("");
            results.hidden = false;
            renderEpisode();
        }
        catch (error) {
            if (current === request) status.textContent = error.message;
        }
    }

    function selectedEpisode() {
        return summary?.episodes.find(episode => String(episode.episode) === episodePicker.value);
    }

    function newsMarker(prices) {
        const round = summary.event_round;
        return Number.isInteger(round) && round >= 0 && round < prices.length - 1 ? round : null;
    }

    function renderSummary(episode, eventRound) {
        $("control-value").textContent = usd(episode.control_mean_final_value);
        $("insider-value").textContent = usd(episode.insider_mean_final_value);
        $("insider-value-context").textContent = episode.insider_mean_final_value === null
            ? "No insider agents" : "Mean final value";
        $("max-drawdown").textContent = percent(episode.max_drawdown);
        $("drawdown-context").textContent = episode.drawdown_trough_settlement === null
            ? "No decline from a prior peak"
            : `${settlementLabel(episode.drawdown_peak_settlement)} → ${settlementLabel(episode.drawdown_trough_settlement).toLowerCase()}`;
        $("news-return").textContent = signed(episode.news_round_return, percent);
        $("news-return").className = tone(episode.news_round_return);
        $("news-return-context").textContent = eventRound === null
            ? "No news round in this episode" : `Open to close of round ${eventRound + 1}`;
        $("final-price").textContent = usd(episode.final_price);
        $("round-volatility").textContent = percent(episode.price_volatility);
        $("copy-rate").textContent = percent(episode.copy_rate);
        $("adjustment-rounds").textContent = episode.price_adjustment_rounds ?? "—";
    }

    function renderEpisode() {
        const episode = selectedEpisode();
        if (!episode) return;
        const workbench = runs.find(run => run.id === runPicker.value).kind === "exploratory-workbench";
        const role = insider => insider ? "Insider" : workbench ? "Basic" : "Control";
        const eventRound = newsMarker(episode.prices);
        renderSummary(episode, eventRound);
        $("news-legend").hidden = eventRound === null;
        $("news-legend").textContent = eventRound === null ? "" : `News before round ${eventRound + 1}`;
        $("drawdown-legend").hidden = episode.drawdown_trough_settlement === null;
        $("price-rows").innerHTML = episode.prices.map((price, index) => (
            `<tr><th scope="row">${settlementLabel(index)}</th><td>${usd(price)}</td></tr>`
        )).join("");
        const ranked = [...episode.agents].sort((a, b) => b.pnl - a.pnl);
        $("portfolio-context").textContent = `${ranked.length} agents · Best P/L ${signed(ranked[0].pnl, usd)}`;
        expandedAgent = null;
        agentDetail.hidden = true;
        portfolioRows.innerHTML = ranked.map(agent => (
            `<tr>
                <th scope="row">
                    <button class="run-agent-toggle" type="button" data-agent="${escape(agent.agent)}"
                        aria-expanded="false" aria-controls="agent-detail-row">${escape(agent.name)}</button>
                    <span class="run-agent-role">${role(agent.insider)}</span>
                </th>
                <td>${usd(agent.final_value)}</td>
                <td class="${tone(agent.pnl)}">${signed(agent.pnl, usd)}</td>
                <td class="${tone(agent.roi)}">${signed(agent.roi, percent)}</td>
            </tr>`
        )).join("");
        portfolioRows.append(agentDetail);
        drawPrices(episode, eventRound);
    }

    function toggleAgent(button) {
        expandedAgent?.setAttribute("aria-expanded", "false");
        if (expandedAgent === button) {
            expandedAgent = null;
            agentDetail.hidden = true;
            return;
        }
        expandedAgent = button;
        button.setAttribute("aria-expanded", "true");
        const episode = selectedEpisode();
        const agent = episode.agents[Number(button.dataset.agent)];
        const eventRound = newsMarker(episode.prices);
        $("agent-detail-title").textContent = `${agent.name} · Portfolio history`;
        $("agent-roi").textContent = signed(agent.roi, percent);
        $("agent-roi").className = tone(agent.roi);
        $("agent-excess-roi").textContent = signed(agent.excess_roi, percentagePoints);
        $("agent-excess-roi").className = tone(agent.excess_roi);
        $("agent-hold-context").textContent = agent.hold_roi === null
            ? "ROI requires a positive starting value"
            : `Starting position held at the observed prices earned ${signed(agent.hold_roi, percent)}`;
        $("agent-news-legend").hidden = eventRound === null;
        $("agent-news-legend").textContent = eventRound === null ? "" : `News before round ${eventRound + 1}`;
        $("agent-history-rows").innerHTML = agent.history.map((point, index) => (
            `<tr><th scope="row">${settlementLabel(index)}</th>
                <td>${escape(point.action ?? "—")}</td><td>${usd(point.cash)}</td>
                <td>${escape(point.units)}</td><td>${usd(point.value)}</td></tr>`
        )).join("");
        button.closest("tr").after(agentDetail);
        agentDetail.hidden = false;
        drawAgentHistory();
    }

    function drawAgentHistory() {
        const episode = selectedEpisode();
        if (!expandedAgent || !episode) return;
        const { history } = episode.agents[Number(expandedAgent.dataset.agent)];
        const dots = history.flatMap((point, index) => point.action === "buy" || point.action === "sell"
            ? [{ index, value: point.value, color: orderColors[point.action] }] : []);
        drawTimeline($("agent-portfolio-chart"), [
            { values: history.map(point => point.value), color: "#2b654d" },
            { values: history.map(point => point.cash), color: "#536475", dashed: true },
        ], { eventRound: newsMarker(episode.prices), dots });
    }

    function drawPrices(episode, eventRound) {
        const { prices, drawdown_peak_settlement: peak, drawdown_trough_settlement: trough } = episode;
        const drawdown = trough === null ? null : [peak, trough];
        const dots = drawdown?.map(index => ({ index, value: prices[index], color: "#a03c32" }));
        drawTimeline($("run-price-chart"), [{ values: prices, color: "#2b654d" }],
            { eventRound, drawdown, dots });
    }

    function drawTimeline(canvas, series, { eventRound, drawdown = null, dots = [] }) {
        const width = canvas.clientWidth;
        if (!width) return;
        const height = 220;
        const density = window.devicePixelRatio || 1;
        canvas.width = width * density;
        canvas.height = height * density;
        const context = canvas.getContext("2d");
        if (!context) return;
        context.scale(density, density);
        const allValues = series.flatMap(line => line.values);
        const min = Math.min(...allValues);
        const max = Math.max(...allValues);
        const lastIndex = series[0].values.length - 1;
        const left = 68, right = width - 18, top = 14, bottom = height - 31;
        const x = index => left + index / lastIndex * (right - left);
        const y = price => max === min ? (top + bottom) / 2
            : bottom - (price - min) / (max - min) * (bottom - top);
        if (drawdown) {
            const [peak, trough] = drawdown;
            context.fillStyle = "#f9eeeb";
            context.fillRect(x(peak), top, x(trough) - x(peak), bottom - top);
        }
        context.font = "11px system-ui";
        context.textBaseline = "middle";
        context.textAlign = "right";
        context.fillStyle = "#526359";
        for (const tick of new Set([min, (min + max) / 2, max])) {
            context.fillText(usd(tick), left - 8, y(tick), left - 12);
            context.strokeStyle = "#e0e7e0";
            context.beginPath();
            context.moveTo(left, y(tick));
            context.lineTo(right, y(tick));
            context.stroke();
        }
        if (eventRound !== null) {
            context.strokeStyle = "#a77535";
            context.setLineDash([4, 4]);
            context.beginPath();
            context.moveTo(x(eventRound), top);
            context.lineTo(x(eventRound), bottom);
            context.stroke();
            context.setLineDash([]);
        }
        for (const line of series) {
            context.strokeStyle = line.color;
            context.lineWidth = line.dashed ? 1.8 : 2.5;
            context.setLineDash(line.dashed ? [5, 4] : []);
            context.beginPath();
            line.values.forEach((value, index) => index ? context.lineTo(x(index), y(value))
                : context.moveTo(x(index), y(value)));
            context.stroke();
        }
        context.setLineDash([]);
        for (const dot of dots) {
            context.fillStyle = dot.color;
            context.strokeStyle = "#fff";
            context.lineWidth = 1;
            context.beginPath();
            context.arc(x(dot.index), y(dot.value), 4.5, 0, Math.PI * 2);
            context.fill();
            context.stroke();
        }
        context.fillStyle = "#526359";
        context.textAlign = "left";
        context.fillText("Start", left, bottom + 19);
        context.textAlign = "right";
        context.fillText(`Round ${lastIndex}`, right, bottom + 19);
        context.textAlign = "center";
        const segments = Math.min(lastIndex, width > 550 ? 5 : 3);
        for (let tick = 1; tick < segments; tick++) {
            const index = Math.round(tick * lastIndex / segments);
            context.fillText(`Round ${index}`, x(index), bottom + 19);
        }
    }

    function openLocation() {
        const [view, query] = location.hash.slice(1).split("?");
        const params = new URLSearchParams(query);
        const compare = ["comparison", "pilot", "sizes"].includes(view);
        const inspect = view === "runs" || view === "threshold";
        showView(compare || inspect);
        if (compare) {
            showAnalysis("comparison");
            document.dispatchEvent(new CustomEvent("open-comparison", {
                detail: { view, event: params.get("event"), metric: params.get("metric") },
            }));
        } else if (inspect) {
            showAnalysis(view === "runs" ? "episodes" : "threshold");
            refreshRuns(view === "runs" ? params.get("run") : null);
        }
    }
    window.addEventListener("hashchange", openLocation);
    document.addEventListener("DOMContentLoaded", openLocation);
    const views = { workbench: "table", runs: "runs", episodes: "runs", comparison: "comparison", threshold: "threshold" };
    for (const [button, view] of Object.entries(views)) {
        $(`show-${button}`).addEventListener("click", () => { location.hash = view; });
    }
    $("refresh-runs").addEventListener("click", openLocation);
    runPicker.addEventListener("change", () => {
        history.replaceState(null, "", `#runs?run=${encodeURIComponent(runPicker.value)}`);
        loadRun();
    });
    episodePicker.addEventListener("change", renderEpisode);
    portfolioRows.addEventListener("click", event => {
        const button = event.target.closest(".run-agent-toggle");
        if (button) toggleAgent(button);
    });
    portfolioRows.closest("details").addEventListener("toggle", drawAgentHistory);
    function redrawCharts() {
        const episode = selectedEpisode();
        if (!runsView.hidden && !episodeView.hidden && !results.hidden && episode) {
            drawPrices(episode, newsMarker(episode.prices));
            drawAgentHistory();
        }
    }
    window.addEventListener("resize", redrawCharts);
})();
