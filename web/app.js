"use strict";
const $ = id => document.getElementById(id);
const escape = value => String(value ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = value => Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const shortModel = value => String(value).split("/").at(-1).replace(/\.gguf$/i, "");
const names = ["The optimist", "The observer", "The strategist", "The skeptic", "The explorer", "The analyst", "The contrarian", "The patient one"];
const positions = [[27, 21], [73, 21], [88, 49], [73, 78], [27, 78], [12, 49], [50, 13], [50, 85]];
const colors = ["#ebce87", "#c5d9e8", "#e6baaa", "#d4c9df", "#c9d6a4", "#9ecbc3", "#dfc5a2", "#c5ccdf"];
let boot, config, scenario, agents = [], session = null;
let draftName = "Untitled experiment";
let connection = { connected: false, models: [] }, busy = false, running = false, pauseRequested = false;
let selectedAgent = null, selectedDecision = null, viewRound = null, inspectorTab = "overview";
let promptOverride = null, promptRequest = 0, editingAgent = null, replayTimer = null, toastTimer;
let executing = false, remoteBusy = false, syncing = false, waitingSince = null;
let agentDialogMode = "decision", dialogRequest = 0, dialogKey = "";
const isBusy = () => busy || remoteBusy;
function avatar(index, className = "") {
    const i = index % colors.length;
    const skin = ["#edbb91", "#bd8366", "#efcba2", "#d69c7a"][i % 4];
    const hair = ["#49493c", "#4b3730", "#6b5040", "#3e4245"][i % 4];
    const styles = [
        `<path d="M25 40q-5-23 14-25q10-9 24 3q13 1 12 22l-8-4-4-13q-13 13-30 7l-2 12Z" fill="${hair}"/>`,
        `<path d="M24 43V27q2-17 24-16q24-3 28 18v19l-8-8-2-17q-18 11-31 3l-4 19Z" fill="${hair}"/><path d="M26 19q22-13 46 0" fill="none" stroke="${hair}" stroke-width="9"/>`,
        `<path d="M24 41q-4-15 4-22l9 2 5-11 12 7 13-3 1 10 9 6-5 15-7-11-4-9q-10 8-26 4l-4 15Z" fill="${hair}"/>`,
        `<path d="M23 68V32q-1-20 26-20q24 0 26 23v36l-14-7-25 2Z" fill="${hair}"/>`
    ];
    const glasses = i % 3 === 1 ? '<g fill="none" stroke="#37483f" stroke-width="2"><rect x="32" y="40" width="14" height="12" rx="5"/><rect x="53" y="40" width="14" height="12" rx="5"/><path d="M46 44h7M28 43h4M67 43h5"/></g>' : "";
    return `<svg class="avatar ${className}" viewBox="0 0 100 100" aria-hidden="true"><defs><clipPath id="clip-${index}"><circle cx="50" cy="50" r="50"/></clipPath></defs><g clip-path="url(#clip-${index})"><path fill="${colors[i]}" d="M0 0h100v100H0z"/>${i % 4 === 3 ? styles[3] : ""}<path d="M13 103q0-32 30-35h14q30 3 32 35" fill="${["#678d79", "#eedfbc", "#7d98b0", "#cf947e"][i % 4]}" stroke="#36463d" stroke-width="1.8"/><path d="M42 63v14q8 9 16 0V63" fill="${skin}" stroke="#36463d" stroke-width="1.8"/><ellipse cx="28" cy="45" rx="5" ry="8" fill="${skin}" stroke="#36463d" stroke-width="1.6"/><ellipse cx="72" cy="45" rx="5" ry="8" fill="${skin}" stroke="#36463d" stroke-width="1.6"/><path d="M28 31q4-15 22-15q23 0 23 23l-3 16q-5 17-20 18Q32 70 29 54Z" fill="${skin}" stroke="#36463d" stroke-width="1.8"/>${i % 4 !== 3 ? styles[i % 4] : `<path d="M27 35q2-20 24-20q22 0 23 22l-10-6-4-9q-13 13-33 13" fill="${hair}"/>`}<g fill="#36463d"><ellipse cx="39" cy="45" rx="2" ry="2.7"/><ellipse cx="61" cy="45" rx="2" ry="2.7"/></g><path d="m50 45-3 10h5M42 59q8 7 16-1" fill="none" stroke="#634c3e" stroke-width="1.7" stroke-linecap="round"/>${glasses}<path d="m32 80 10 16M68 80 58 96" fill="none" stroke="#36463d" stroke-width="1.5" opacity=".5"/></g></svg>`;
}
async function api(path, data, method) {
    const response = await fetch(`/api/${path}`, {
        method: method ?? (data === undefined ? "GET" : "POST"),
        headers: data === undefined ? {} : { "Content-Type": "application/json" },
        body: data === undefined ? undefined : JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) {
        const error = new Error(result.error || "The request could not be completed.");
        error.status = response.status;
        error.state = result.state;
        error.execution = result.execution;
        throw error;
    }
    return result;
}
function toast(message) {
    $("toast").textContent = message;
    $("toast").hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { $("toast").hidden = true; }, 5000);
}
function showError(error) {
    $("notice").innerHTML = `<button aria-label="Dismiss error" data-action="dismiss-error">×</button>${escape(error.message || error)}`;
    $("notice").hidden = false;
}
function acceptSession(value, reset = false) {
    const replaced = reset || session?.id !== value.id;
    session = value;
    draftName = value.name;
    config = { ...value.config };
    scenario = structuredClone(value.scenario);
    agents = value.agents.map(agent => ({ ...agent }));
    remoteBusy = Boolean(value.execution?.busy);
    if (replaced) {
        selectedDecision = null;
        promptOverride = null;
        dialogKey = "";
    }
    if (selectedAgent !== null && selectedAgent >= agents.length)
        selectedAgent = null;
}
function visibleRound() {
    return viewRound ?? (session?.completed ? Math.max(0, session.round - 1) : session?.round ?? 0);
}
function decisionsForRound(round = visibleRound()) { return (session?.decisions || []).filter(d => d.round === round); }
function viewedDecision() {
    if (selectedDecision !== null)
        return session?.decisions[selectedDecision];
    if (selectedAgent !== null) {
        const records = viewRound === null ? session?.decisions || [] : decisionsForRound();
        return records.findLast(d => d.agent === selectedAgent);
    }
    return null;
}
function render() {
    if (!config)
        return;
    const currentRound = session?.round ?? 0;
    const finished = Boolean(session?.completed);
    const round = visibleRound();
    const roundDecisions = decisionsForRound();
    const next = session?.next_agent ?? 0;
    $("session-title").innerHTML = draftName !== "Untitled experiment" ? escape(draftName) : 'A market of minds<span class="title-dot">.</span>';
    const working = isBusy();
    $("session-badge").textContent = viewRound !== null ? "Replay view" : working ? "Thinking…" : finished ? "Completed" : session?.decisions.length ? "In progress" : "Draft session";
    $("session-badge").classList.toggle("running", working);
    const price = viewRound === null ? (session?.price ?? config.start_price) : (session?.price_history[round] ?? config.start_price);
    $("table-price").innerHTML = `${money(price)} <small>USD</small>`;
    $("table-status").textContent = viewRound !== null ? `Round ${round + 1} · Recorded state` : working ? `${agents[next]?.name || "Agent"} is thinking…` : finished ? "Every perspective, recorded." : agents.length ? `${scenario.instrument} · Round ${Math.min(currentRound + 1, config.n_rounds)} of ${config.n_rounds}` : "Your experiment starts here";
    $("agent-count").textContent = `${agents.length} agent${agents.length === 1 ? "" : "s"} at the table`;
    $("round-number").textContent = finished ? "Simulation complete" : agents.length ? `Round ${currentRound + 1} / ${config.n_rounds}` : "Ready to begin";
    $("round-subtitle").textContent = working ? "Waiting for the local model" : finished ? `${session.decisions.length} decisions recorded` : agents.length ? `${next} of ${agents.length} decisions collected` : "Seat an agent to make the first move";
    const canRun = agents.length > 0 && connection.connected && !finished;
    $("step-agent").disabled = working || executing || !canRun;
    $("step-round").disabled = working || executing || !canRun;
    $("run").disabled = !running && (working || executing || !canRun);
    $("run").innerHTML = running ? `<span aria-hidden="true">Ⅱ</span> ${pauseRequested ? "Finishing step…" : "Pause"}` : '<span aria-hidden="true">▶</span> Run simulation';
    $("run").disabled ||= pauseRequested;
    $("configure").disabled = working || executing;
    $("load-session").disabled = working || executing;
    $("save-session").disabled = !session || working || executing;
    $("replay-banner").hidden = viewRound === null;
    $("replay-round").textContent = round + 1;
    $("replay").disabled = !session?.round || working || executing;
    $("replay").innerHTML = replayTimer ? '<span aria-hidden="true">Ⅱ</span> Stop replay' : '<span aria-hidden="true">↺</span> Replay';
    renderSeats(roundDecisions, next);
    renderInspector();
    renderTimeline();
    renderWaiting();
    refreshAgentDialog();
}
function renderSeats(decisions, next) {
    const count = Math.max(6, agents.length);
    const markup = [];
    for (let i = 0; i < count; i++) {
        const [x, y] = positions[i] || [50 + 43 * Math.sin(i * 2 * Math.PI / count), 49 - 33 * Math.cos(i * 2 * Math.PI / count)];
        const agent = agents[i];
        const active = agent && !session?.completed && viewRound === null && next === i;
        const decision = decisions.find(d => d.agent === i) || (viewRound === null ? session?.decisions.findLast(d => d.agent === i) : null);
        markup.push(`<div class="seat ${!agent ? "empty-seat" : ""} ${!agent && i === agents.length ? "primary-seat" : ""} ${active ? "active" : ""} ${active && isBusy() ? "thinking" : ""}" style="left:${x}%;top:${y}%">
      <button class="seat-main ${selectedAgent === i ? "selected" : ""}" data-action="${agent ? "select-agent" : "add-agent"}" ${agent ? `data-agent="${i}"` : ""} ${!agent && (isBusy() || executing) ? "disabled" : ""} aria-label="${agent ? `Inspect ${escape(agent.name)}` : "Add an agent"}">${agent ? avatar(i) : '<span class="empty-circle" aria-hidden="true">+</span>'}<span class="seat-name">${agent ? escape(agent.name) : i === agents.length ? "Add an agent" : "Open seat"}</span>${agent ? `<span class="seat-model">${escape(shortModel(agent.model))}</span>` : ""}</button>
      ${active && isBusy() ? '<span class="action-badge waiting">thinking…</span>' : decision ? `<span class="action-badge ${escape(decision.executed_action || decision.action)}" title="Round ${decision.round + 1}">${escape((decision.executed_action || decision.action).toUpperCase())} · R${decision.round + 1}</span>` : ""}</div>`);
    }
    if (agents.length >= 6 && agents.length < 8)
        markup.push(`<button class="add-small" data-action="add-agent" aria-label="Add another agent" ${isBusy() || executing ? "disabled" : ""}>+</button>`);
    $("seats").innerHTML = markup.join("");
}
const emptyArt = `<div class="inspector-empty-art" aria-hidden="true"><svg viewBox="0 0 170 130" fill="none"><path d="M25 84 60 43l41 7 35 41-24 22-59-2Z" fill="#f2f4e9"/><path d="m39 93 6-55 54 3-5 59Z" fill="#fbfcf4" stroke="#586e4b" stroke-width="1.8"/><path d="m50 54 32 2m-33 9 25 2m-26 9 34 2" stroke="#b4c49e" stroke-width="3" stroke-linecap="round"/><path d="m80 83 8-55 47 7-8 53Z" fill="#dcebd3" stroke="#586e4b" stroke-width="1.8"/><path d="m94 43 27 4m-29 6 18 3" stroke="#a8bd91" stroke-width="3" stroke-linecap="round"/><path d="m98 74 7-9 8 4 10-11" stroke="#668e56" stroke-width="2" stroke-linecap="round"/><path d="m39 22 1-7m-8 12-6-2m12 86-2 7m109-36 6-3m-4-8 3 2" stroke="#adbda1" stroke-width="1.5" stroke-linecap="round"/></svg></div>`;
function renderInspector() {
    $("overview-tab").setAttribute("aria-selected", String(inspectorTab === "overview"));
    $("prompt-tab").setAttribute("aria-selected", String(inspectorTab === "prompt"));
    $("overview-panel").hidden = inspectorTab !== "overview";
    $("prompt-panel").hidden = inspectorTab !== "prompt";
    const agent = selectedAgent === null ? null : agents[selectedAgent];
    const decision = viewedDecision();
    let html;
    if (agent) {
        const portfolio = viewRound === null ? session?.portfolios[selectedAgent] : decisionsForRound().find(d => d.agent === selectedAgent);
        html = `<div class="selected-agent-heading">${avatar(selectedAgent + 40)}<div><h2>${escape(agent.name)}</h2><p>${escape(agent.model)}</p></div></div><div class="detail-row"><span>Policy</span><strong>Basic · no adapter</strong></div><div class="detail-row"><span>Temperature</span><strong>${agent.temperature}</strong></div><div class="detail-row"><span>Output budget</span><strong>${agent.max_tokens} tokens</strong></div><div class="detail-row"><span>Cash</span><strong>$${money(portfolio?.cash ?? config.start_cash)}</strong></div><div class="detail-row"><span>Units held</span><strong>${portfolio?.units ?? config.start_units}</strong></div>`;
        if (decision)
            html += `<div class="inspector-card"><h3>Decision · Round ${decision.round + 1} <span class="action-badge ${escape(decision.executed_action || decision.action)}">${escape((decision.executed_action || decision.action).toUpperCase())}</span></h3><p class="latest-reason">${escape(decision.reason || "No reason returned.")}</p><div class="detail-row"><span>Response time</span><strong>${Number(decision.latency_s).toFixed(2)} s</strong></div>${!decision.valid ? '<p class="form-error">Invalid response recorded as hold.</p>' : ""}${decision.executed_action && decision.executed_action !== decision.action ? '<p class="field-help">The order was infeasible and settled as hold.</p>' : ""}<button class="outline-button" data-action="show-prompt">Inspect this call</button><details class="raw-toggle"><summary>Raw model response</summary><pre class="prompt-text">${escape(decision.raw)}</pre></details></div>`;
        if (!isBusy() && !executing)
            html += `<div class="inspector-card"><button class="outline-button" data-action="edit-agent" data-agent="${selectedAgent}">Edit agent</button> <button class="agent-remove" data-action="remove-agent" data-agent="${selectedAgent}">Remove seat</button>${session?.decisions.length ? '<p class="field-help">Editing the roster starts a fresh session. The previous run stays saved.</p>' : ""}</div>`;
    }
    else {
        html = `${!session?.decisions.length ? emptyArt : ""}<h2>${isBusy() ? "A mind at work." : session?.completed ? "The table has spoken." : session?.decisions.length ? "Watch the market unfold." : "Ready when you are."}</h2><p>${isBusy() ? "The next agent is reading the current market. Its response will appear here." : session?.completed ? "Explore the decisions, inspect every prompt, or replay the recorded rounds." : session?.decisions.length ? "Select an agent to see its portfolio, reasoning and the exact call behind its decision." : "Build a small society of agents, then step through their decisions at your own pace."}</p><div class="inspector-card"><h3>Table setup</h3><div class="detail-row"><span>Instrument</span><strong>${escape(scenario.instrument)}</strong></div><div class="detail-row"><span>Rounds</span><strong>${config.n_rounds}</strong></div><div class="detail-row"><span>Random seed</span><strong class="mono">${config.seed}</strong></div><div class="detail-row"><span>Price impact</span><strong>${config.impact}</strong></div></div>`;
        const counts = { buy: 0, hold: 0, sell: 0 };
        decisionsForRound().forEach(d => { counts[d.executed_action || d.action]++; });
        if (session?.decisions.length)
            html += `<div class="action-counts">${Object.entries(counts).map(([action, count]) => `<div class="${action}"><strong>${count}</strong><span>${action.toUpperCase()}</span></div>`).join("")}</div>`;
    }
    html += settlementMarkup();
    if (session && config.context_version !== 2)
        html += '<div class="inspector-tip"><div>This saved run keeps its original prompt and previous-round context. A fresh table uses the updated objective and ten rounds of order history.<br><button class="outline-button fresh-table" data-action="fresh-session">New run with this table</button></div></div>';
    const news = scenario.news.filter(n => n.round <= visibleRound());
    html += `<div class="inspector-card"><h3><span aria-hidden="true">▤</span> Public information</h3>${news.length ? news.slice(-2).map(n => `<div class="news-item"><small>ROUND ${n.round + 1} · ${escape(n.date || "Scheduled news")}</small>${escape(n.text)}</div>`).join("") : '<p>No news released yet.</p>'}</div>`;
    if (!agent)
        html += '<div class="inspector-tip"><span aria-hidden="true">✧</span><div>Start with 2–4 agents. Click any seat to inspect the decisions behind the market.</div></div>';
    $("overview-panel").innerHTML = html;
    if (inspectorTab === "prompt")
        renderPrompt();
}
async function renderPrompt() {
    const token = ++promptRequest;
    const decision = viewedDecision();
    const target = session?.next_agent ?? 0;
    if (!agents.length) {
        $("prompt-panel").innerHTML = '<h2>See what they see.</h2><p>Add an agent to preview the actual messages sent to LM Studio.</p><div class="inspector-tip">The prompt contains only public news, market history and the agent’s own portfolio.</div>';
        return;
    }
    if (decision) {
        $("prompt-panel").innerHTML = `<h2>${escape(agents[decision.agent]?.name)}</h2><p>Recorded call · Round ${decision.round + 1} · ${Number(decision.latency_s).toFixed(2)} s</p>${decision.messages.map(message => `<div class="prompt-label">${escape(message.role.toUpperCase())}<span>sent to model</span></div><pre class="prompt-text">${escape(message.content)}</pre>`).join("")}<div class="inspector-tip">Recorded prompts are read-only. Return to the live table to customize the next call.</div><button class="outline-button" data-action="next-prompt" style="margin-top:16px">Preview next call</button>`;
        return;
    }
    if (session?.completed || viewRound !== null) {
        $("prompt-panel").innerHTML = '<h2>Every call, recorded.</h2><p>Select an agent or a decision below to inspect its saved prompt and raw response.</p>';
        return;
    }
    if (isBusy()) {
        $("prompt-panel").innerHTML = `<h2>${escape(agents[target]?.name)}</h2><p class="thinking-label">Waiting for the current call…</p><p>The exact sent prompt will be available with the response.</p>`;
        return;
    }
    $("prompt-panel").innerHTML = '<p class="thinking-label">Preparing the next prompt…</p>';
    try {
        const result = await api("preview", { agent: target });
        if (token !== promptRequest || inspectorTab !== "prompt")
            return;
        const system = result.messages.find(m => m.role === "system")?.content || "";
        const user = result.messages.find(m => m.role === "user")?.content || "";
        $("prompt-panel").innerHTML = `<h2>Next: ${escape(agents[target]?.name)}</h2><p>Live preview · Round ${(session?.round ?? 0) + 1} · Next agent step</p><label class="prompt-label" for="system-override">SYSTEM <span>editable for the next call</span></label><textarea id="system-override" rows="9" spellcheck="false">${escape(promptOverride ?? system)}</textarea><div class="prompt-actions"><span>Applied to the next agent step only</span><button data-action="reset-prompt">Reset</button></div><div id="override-note" class="prompt-override-note" ${promptOverride === null ? "hidden" : ""}>Custom system instruction. This call is exploratory.</div><div class="prompt-label">USER <span>generated from current state</span></div><pre class="prompt-text">${escape(user)}</pre><div class="inspector-tip">All agents see the same pre-settlement market in a round. Only their own portfolios differ.</div>`;
        $("system-override").addEventListener("input", event => {
            promptOverride = event.target.value === system ? null : event.target.value;
            $("override-note").hidden = promptOverride === null;
        });
    }
    catch (error) {
        if (token === promptRequest)
            $("prompt-panel").innerHTML = `<p class="form-error">${escape(error.message)}</p>`;
    }
}
function observation(messages) {
    try {
        const text = messages.find(message => message.role === "user")?.content || "";
        return JSON.parse(text.replace(/\n\/no_think\s*$/, ""));
    }
    catch {
        return null;
    }
}
function contextMarkup(messages, agentId) {
    const context = observation(messages);
    if (!context)
        return "";
    const others = Array.isArray(context.others_last)
        ? context.others_last.map((action, index) => `${agents.filter((_, i) => i !== agentId)[index]?.name || `Agent ${index + 1}`}: ${action.toUpperCase()}`).join(" · ")
        : Object.entries(context.others_last || {}).map(([action, count]) => `${count} ${action}`).join(" · ");
    const history = context.market_history || [];
    const rows = history.map(item => {
        const orders = Array.isArray(item.others)
            ? item.others.map(other => `${escape(other.name)} <span class="action-badge ${escape(other.action)}">${escape(other.action.toUpperCase())}</span>`).join(" ")
            : escape(Object.entries(item.others).map(([action, count]) => `${count} ${action}`).join(" · "));
        return `<tr><td>${item.round + 1}</td><td>${money(item.price)} → ${money(item.price_after)}</td><td>${orders || "No peer orders"}</td></tr>`;
    }).join("");
    return `<section class="call-context"><h3>What this agent knew</h3><div class="call-metrics"><div><span>Round</span><strong>${context.round + 1}${context.n_rounds ? ` / ${context.n_rounds}` : ""}</strong></div><div><span>Cash before trade</span><strong>$${money(context.cash)}</strong></div><div><span>Units before trade</span><strong>${context.units}</strong></div><div><span>Market price</span><strong>$${money(context.prices?.at(-1) || 0)}</strong></div></div><p class="peer-summary"><strong>Others, previous round:</strong> ${escape(others || "No previous orders")}</p><details class="context-details" ${history.length ? "open" : ""}><summary>Public order history · ${history.length} recorded rounds</summary>${history.length ? `<div class="context-table-scroll"><table class="context-table"><thead><tr><th>Round</th><th>Price</th><th>Other agents’ executed orders</th></tr></thead><tbody>${rows}</tbody></table></div>` : `<p class="field-help">${config.context_version === 2 ? "No settled rounds were available for this call." : "This saved session uses the original context: previous-round orders only. Fresh tables include ten rounds of public order history."}</p>`}</details><details class="context-details"><summary>Public news seen by the agent · ${(context.news || []).length}</summary><div class="call-news">${(context.news || []).map(news => `<p>${escape(news)}</p>`).join("") || "No public news."}</div></details></section>`;
}
function settlementMarkup() {
    if (!session?.round)
        return `<div class="settlement-note"><strong>Price updates after settlement.</strong><p>All ${agents.length} agents decide against the same market state. Their orders settle together at the end of the round.</p></div>`;
    const round = viewRound === null ? session.round - 1 : Math.min(viewRound, session.round - 1);
    const records = session.decisions.filter(d => d.round === round && d.executed_action !== null);
    const count = action => records.filter(d => d.executed_action === action).length;
    const before = session.price_history[round], after = session.price_history[round + 1];
    const unchanged = Math.abs(after - before) < 1e-9;
    const explanation = unchanged ? count("hold") === records.length ? "Every executed decision was HOLD. No orders moved the price." : config.impact === 0 ? "Price impact is zero. Orders change portfolios without moving the quoted price." : "Buy and sell orders balanced. The price stayed unchanged." : `${count("buy") > count("sell") ? "More buys than sells" : "More sells than buys"} moved the price after settlement.`;
    return `<div class="settlement-note"><strong>Round ${round + 1} · ${count("buy")} buy / ${count("hold")} hold / ${count("sell")} sell</strong><p>${explanation}</p><span>$${money(before)} → $${money(after)}</span>${records.some(d => !d.valid) ? '<p class="form-error">Some replies were invalid and converted to HOLD. Inspect the raw responses.</p>' : ""}</div>`;
}
function openAgentInspector(agentId, decisionIndex = null) {
    selectedAgent = agentId;
    selectedDecision = decisionIndex;
    agentDialogMode = viewedDecision() ? "decision" : "preview";
    dialogKey = "";
    const dialog = $("agent-inspector");
    if (!dialog.open)
        dialog.showModal();
    render();
}
function refreshAgentDialog() {
    if (!$("agent-inspector").open || selectedAgent === null)
        return;
    const key = [session?.id, session?.decisions.length, selectedAgent, selectedDecision, agentDialogMode, isBusy(), viewRound].join(":");
    if (key === dialogKey || document.activeElement?.id === "call-system-override")
        return;
    dialogKey = key;
    renderAgentDialog();
}
async function renderAgentDialog() {
    const token = ++dialogRequest, agentId = selectedAgent, agent = agents[agentId];
    if (!agent)
        return;
    $("agent-inspector-title").textContent = agent.name;
    const decision = agentDialogMode === "decision" ? viewedDecision() : null;
    const history = (session?.decisions || []).map((d, index) => ({ d, index })).filter(item => item.d.agent === agentId).reverse();
    const selectedIndex = decision ? session.decisions.indexOf(decision) : null;
    const next = agentId === (session?.next_agent ?? 0) && !session?.completed;
    const rail = `<nav class="call-history" aria-label="${escape(agent.name)} call history"><div class="call-agent">${avatar(agentId + 48)}<div><strong>${escape(agent.name)}</strong><small>${escape(shortModel(agent.model))}</small></div></div><button class="call-history-item ${agentDialogMode === "preview" ? "chosen" : ""}" data-action="inspect-preview"><strong>${next ? "Next decision" : "Current-state preview"}</strong><small>${next ? "Preview the next real call" : "Read-only · this agent is not next"}</small></button><h3>Recorded decisions · ${history.length}</h3>${history.map(({ d, index }) => `<button class="call-history-item ${index === selectedIndex ? "chosen" : ""}" data-action="inspect-decision" data-decision="${index}"><span>Round ${d.round + 1}<span class="action-badge ${escape(d.executed_action || d.action)}">${escape((d.executed_action || d.action).toUpperCase())}</span></span><small>${Number(d.latency_s).toFixed(2)}s · ${!d.valid ? "Invalid reply" : d.executed_action === null ? "Awaiting settlement" : "Settled"}</small></button>`).join("") || '<p class="field-help">No calls yet. Preview the context before starting.</p>'}<p class="call-memory-note">Each round is a fresh model call. Its explicit market context is shown here; there is no hidden chat memory.</p></nav>`;
    const container = $("agent-inspector-content");
    container.innerHTML = `<div class="call-layout">${rail}<div class="call-main" id="call-main"><p>Preparing the call details…</p></div></div>`;
    try {
        let messages = decision?.messages;
        if (!messages)
            messages = (await api("preview", { agent: agentId })).messages;
        if (token !== dialogRequest || agentId !== selectedAgent || !$("agent-inspector").open)
            return;
        const system = messages.find(m => m.role === "system")?.content || "";
        const user = messages.find(m => m.role === "user")?.content || "";
        const canEdit = !decision && next && !isBusy() && !executing;
        const verdict = decision ? `<section class="call-verdict ${escape(decision.executed_action || decision.action)}"><div><span class="micro-label">ROUND ${decision.round + 1} · ${decision.valid ? "VALID RESPONSE" : "INVALID RESPONSE"}</span><h3>${escape((decision.executed_action || decision.action).toUpperCase())}<small>${Number(decision.latency_s).toFixed(2)}s</small></h3></div><p>${escape(decision.reason || "No reason returned.")}</p>${decision.executed_action !== null && decision.action !== decision.executed_action ? `<p>The requested ${escape(decision.action.toUpperCase())} was infeasible and settled as HOLD.</p>` : ""}</section>` : `<div class="call-preview-note"><strong>${next ? "This is the next model call." : "Preview for this agent against the current state."}</strong><p>${next ? "Edit the system instruction below to change this call only." : `The next agent is ${escape(agents[session?.next_agent]?.name || "none")}. You can inspect this preview; execution follows the table’s agent order.`}</p>${isBusy() ? '<p class="thinking-label">A response is being generated. Recorded calls remain available.</p>' : ""}</div>`;
        const executed = decision?.executed_action;
        const delta = executed === "buy" ? 1 : executed === "sell" ? -1 : 0;
        const effect = decision && executed !== null ? `<div class="call-effect"><strong>Settlement effect</strong><span>Cash $${money(decision.cash)} → $${money(decision.cash - delta * decision.price)}</span><span>Units ${decision.units} → ${decision.units + delta}</span><span>Market price $${money(decision.price)} → $${money(session.price_history[decision.round + 1])}</span></div>` : decision ? '<p class="field-help">This decision is recorded. Portfolios and price will update after all agents decide.</p>' : "";
        const systemBody = canEdit ? `<textarea id="call-system-override" rows="7" spellcheck="false">${escape(promptOverride ?? system)}</textarea><div class="prompt-actions"><span>Override affects one next call only</span><button data-action="reset-call-prompt">Reset</button></div>` : `<pre>${escape(!decision && next && promptOverride !== null ? promptOverride : system)}</pre>`;
        $("call-main").innerHTML = `${verdict}${effect}${contextMarkup(messages, agentId)}<section class="call-conversation"><h3>${decision ? "Exact conversation" : next ? "Messages for the next call" : "Read-only preview messages"}</h3><article class="message-card system"><div class="message-role">SYSTEM <span>${decision ? "Sent instruction" : canEdit ? "Editable next-call instruction" : "Instruction preview"}</span></div>${systemBody}</article><article class="message-card user"><div class="message-role">USER <span>Generated market observation</span></div><details><summary>Show exact observation JSON</summary><pre>${escape(user)}</pre></details></article>${decision ? `<article class="message-card assistant"><div class="message-role">ASSISTANT <span>Raw model response</span></div><pre>${escape(decision.raw)}</pre></article>` : ""}</section>${!decision && next ? `<button class="primary-button call-run" data-action="run-inspected" ${!canEdit || !connection.connected ? "disabled" : ""}>Run this decision</button>` : ""}<p class="field-help">${agent.instructions ? "This agent has custom instructions, included in SYSTEM." : "This agent uses the shared basic policy. Its name is a display label."}</p>`;
        if (canEdit)
            $("call-system-override").addEventListener("input", event => { promptOverride = event.target.value === system ? null : event.target.value; });
    }
    catch (error) {
        if (token === dialogRequest)
            $("call-main").innerHTML = `<p class="form-error">${escape(error.message)}</p>`;
    }
}
function renderTimeline() {
    const settled = session?.round ?? 0;
    $("timeline-count").textContent = `${settled} recorded`;
    $("timeline").innerHTML = Array.from({ length: config.n_rounds }, (_, r) => `<div class="timeline-round"><button data-action="view-round" data-round="${r}" class="${r < settled ? "done" : ""} ${r === settled && !session?.completed ? "current" : ""} ${scenario.news.some(n => n.round === r) ? "released" : ""} ${viewRound === r ? "viewing" : ""}" ${r > settled || r === settled && session?.completed ? "disabled" : ""} aria-label="${r < settled ? "View" : "Current"} round ${r + 1}${scenario.news.some(n => n.round === r) ? ", public news" : ""}" title="Round ${r + 1}${scenario.news.some(n => n.round === r) ? " · news release" : ""}">${r + 1}</button></div>`).join("");
    const visible = viewRound === null ? (session?.decisions || []).slice(-4) : decisionsForRound().slice(-4);
    $("decision-trace").innerHTML = visible.length ? visible.map(d => `<button class="trace-decision" data-action="select-decision" data-decision="${session.decisions.indexOf(d)}"><span>R${d.round + 1} · ${escape(agents[d.agent]?.name)}</span><span class="action-badge ${escape(d.executed_action || d.action)}">${escape((d.executed_action || d.action).toUpperCase())}</span><span>${Number(d.latency_s).toFixed(1)}s</span></button>`).join("") : '<span class="trace-empty">No decisions yet — the floor is yours.</span>';
}
async function checkConnection() {
    $("refresh-connection").classList.add("loading");
    $("connection-label").textContent = "Checking LM Studio…";
    $("retry-connection").disabled = true;
    try {
        connection = await api("connection");
    }
    catch (error) {
        connection = { connected: false, models: [], error: error.message };
    }
    finally {
        $("refresh-connection").classList.remove("loading");
        $("retry-connection").disabled = false;
    }
    renderConnection();
}
function renderConnection() {
    $("connection").classList.toggle("online", connection.connected);
    $("connection").classList.toggle("offline", !connection.connected);
    $("connection-label").textContent = connection.connected ? `LM Studio connected · ${connection.models.length} model${connection.models.length === 1 ? "" : "s"}` : "Connect LM Studio";
    $("connection-detail").innerHTML = `<div class="endpoint mono">${escape(connection.base_url || config.base_url)}</div>${connection.connected ? `<div class="connection-models"><strong>${connection.models.length} model${connection.models.length === 1 ? "" : "s"} available</strong><br>${connection.models.map(escape).join("<br>")}</div>` : `<p class="form-error">${escape(connection.error || "The server is not reachable yet.")}</p>`}`;
    render();
}
function openAgent(index = null) {
    if (isBusy() || executing)
        return;
    if (!connection.connected || !connection.models.length) {
        $("connection-dialog").showModal();
        return;
    }
    if (index === null && agents.length >= 8) {
        toast("This first workbench supports eight seats.");
        return;
    }
    editingAgent = index;
    const agent = index === null ? null : agents[index];
    $("agent-dialog-title").textContent = agent ? "Tune this perspective." : "A new perspective.";
    $("agent-preview").innerHTML = `${avatar((index ?? agents.length) + 24)}<div><strong>Basic trading agent</strong><p>${session?.decisions.length ? "Saving these changes starts a fresh table." : "An independent mind, with its own portfolio."}</p></div>`;
    $("agent-name").value = agent?.name || names[agents.length % names.length];
    $("agent-model").innerHTML = connection.models.map(m => `<option value="${escape(m)}">Basic · ${escape(m)}</option>`).join("");
    if (agent && connection.models.includes(agent.model))
        $("agent-model").value = agent.model;
    $("agent-temperature").value = agent?.temperature ?? config.temperature;
    $("agent-tokens").value = agent?.max_tokens ?? config.max_tokens;
    $("agent-instructions").value = agent?.instructions ?? "";
    $("agent-test-result").hidden = true;
    $("seat-agent").textContent = agent ? "Save agent" : "Add to table";
    $("agent-dialog").showModal();
}
async function newSession(newAgents = agents, newConfig = config, newScenario = scenario, name = draftName) {
    const hadDecisions = Boolean(session?.decisions.length);
    stopReplay();
    busy = true;
    render();
    try {
        const value = await api("sessions", { name, config: newConfig, scenario: newScenario, agents: newAgents });
        acceptSession(value, true);
        viewRound = null;
        if (hadDecisions)
            toast("Previous run saved. A fresh table is ready.");
    }
    finally {
        busy = false;
        render();
    }
}
function openConfig() {
    if (isBusy() || executing)
        return;
    $("experiment-name").value = draftName;
    const fields = { rounds: "n_rounds", seed: "seed", price: "start_price", impact: "impact", cash: "start_cash", units: "start_units", observation: "observation" };
    Object.entries(fields).forEach(([field, key]) => { $("config-" + field).value = config[key]; });
    $("config-news").value = JSON.stringify(scenario.news, null, 2);
    $("config-error").hidden = true;
    $("config-dialog").showModal();
}
async function execute(mode) {
    if (isBusy() || executing)
        return;
    executing = true;
    running = mode !== "agent";
    pauseRequested = false;
    stopReplay();
    viewRound = null;
    const goal = mode === "round" ? (session?.round ?? 0) + 1 : Infinity;
    try {
        do {
            busy = true;
            waitingSince = Date.now();
            render();
            const request = { session_id: session.id, decision_count: session.decisions.length };
            if (promptOverride !== null)
                request.prompt_override = promptOverride;
            const result = await api("step", request);
            acceptSession(result);
            promptOverride = null;
            busy = false;
            waitingSince = null;
            $("notice").hidden = true;
            render();
            if (mode === "agent" || session.completed || session.round >= goal || pauseRequested)
                break;
        } while (true);
        if (session.completed)
            toast("Simulation complete. Every call has been saved.");
    }
    catch (error) {
        if (error.state)
            acceptSession(error.state);
        if (error.status === 409) {
            remoteBusy = Boolean(error.execution?.busy ?? error.state?.execution?.busy);
            $("notice").hidden = true;
            toast(remoteBusy ? "A request is finishing. The table will update automatically." : "The table changed in another tab. State synchronized; you can continue.");
        }
        else {
            showError(error);
        }
    }
    finally {
        busy = false;
        executing = false;
        running = false;
        pauseRequested = false;
        waitingSince = null;
        render();
        await syncSession();
    }
}
function renderWaiting() {
    const element = $("execution-status");
    element.hidden = !isBusy();
    if (!isBusy())
        return;
    const since = session?.execution?.started_at ? Date.parse(session.execution.started_at) : waitingSince;
    const elapsed = since ? Math.max(0, Math.floor((Date.now() - since) / 1000)) : 0;
    const agent = agents[session?.execution?.agent ?? session?.next_agent ?? 0];
    element.textContent = `${agent?.name || "Local model"} · ${elapsed}s · ${pauseRequested ? "Pause requested. Finishing the current response." : "Generating a response. You can inspect recorded calls while waiting."}`;
}
async function syncSession() {
    if (syncing || !session)
        return;
    syncing = true;
    const requestedSession = session.id;
    try {
        const value = await api("session");
        if (session.id !== requestedSession || (value.id === session.id && value.decisions.length < session.decisions.length))
            return;
        const changed = value.id !== session.id || value.decisions.length !== session.decisions.length || Boolean(value.execution?.busy) !== remoteBusy;
        acceptSession(value);
        if (changed)
            render();
        else
            renderWaiting();
    }
    catch (error) {
        if (error.status !== 409 && error.status !== 404)
            console.warn("Could not refresh session status.");
    }
    finally {
        syncing = false;
    }
}
function stopReplay() {
    if (replayTimer)
        clearInterval(replayTimer);
    replayTimer = null;
}
function downloadSession(payload) {
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${(session.name || "experiment").replace(/[^a-z0-9_-]/gi, "-")}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
document.addEventListener("click", async (event) => {
    const element = event.target.closest("[data-action]");
    if (!element || element.disabled)
        return;
    const action = element.dataset.action;
    try {
        if (action === "dismiss-error")
            $("notice").hidden = true;
        if (action === "table-overview") {
            stopReplay();
            selectedAgent = null;
            selectedDecision = null;
            viewRound = null;
            inspectorTab = "overview";
            render();
        }
        if (action === "fresh-session") {
            if (isBusy() || executing)
                return;
            await newSession();
        }
        if (action === "add-agent")
            openAgent();
        if (action === "select-agent")
            openAgentInspector(Number(element.dataset.agent));
        if (action === "edit-agent") {
            $("agent-inspector").close();
            openAgent(Number(element.dataset.agent));
        }
        if (action === "remove-agent") {
            const next = agents.filter((_, i) => i !== Number(element.dataset.agent)).map((a, i) => ({ ...a, id: i }));
            selectedAgent = null;
            await newSession(next);
        }
        if (action === "view-round") {
            stopReplay();
            viewRound = Number(element.dataset.round) === (session?.round ?? 0) ? null : Number(element.dataset.round);
            selectedDecision = null;
            render();
        }
        if (action === "select-decision") {
            const index = Number(element.dataset.decision);
            openAgentInspector(session.decisions[index].agent, index);
        }
        if (action === "show-prompt") {
            if (selectedAgent !== null)
                openAgentInspector(selectedAgent, selectedDecision);
        }
        if (action === "inspect-decision") {
            selectedDecision = Number(element.dataset.decision);
            agentDialogMode = "decision";
            dialogKey = "";
            render();
        }
        if (action === "inspect-preview") {
            agentDialogMode = "preview";
            dialogKey = "";
            render();
        }
        if (action === "reset-call-prompt") {
            promptOverride = null;
            dialogKey = "";
            renderAgentDialog();
        }
        if (action === "run-inspected") {
            if (selectedAgent !== session?.next_agent)
                return;
            agentDialogMode = "decision";
            selectedDecision = null;
            await execute("agent");
            dialogKey = "";
            refreshAgentDialog();
        }
        if (action === "reset-prompt") {
            promptOverride = null;
            renderPrompt();
        }
        if (action === "next-prompt") {
            viewRound = null;
            selectedAgent = null;
            selectedDecision = null;
            render();
        }
    }
    catch (error) {
        showError(error);
    }
});
document.querySelectorAll(".close-dialog").forEach(button => button.addEventListener("click", () => button.closest("dialog").close()));
document.querySelectorAll("dialog").forEach(dialog => dialog.addEventListener("click", event => {
    if (event.target === dialog) {
        const r = dialog.getBoundingClientRect();
        if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom)
            dialog.close();
    }
}));
$("connection").addEventListener("click", () => $("connection-dialog").showModal());
$("refresh-connection").addEventListener("click", checkConnection);
$("retry-connection").addEventListener("click", checkConnection);
$("token-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const token = $("studio-token").value.trim();
    if (!token)
        return;
    $("apply-token").disabled = true;
    try {
        connection = await api("connection", { api_key: token });
        $("studio-token").value = "";
        renderConnection();
        if (connection.connected) {
            $("connection-dialog").close();
            toast("LM Studio connected. Take a seat.");
        }
    }
    catch (error) {
        showError(error);
    }
    finally {
        $("apply-token").disabled = false;
    }
});
$("configure").addEventListener("click", openConfig);
$("overview-tab").addEventListener("click", () => { inspectorTab = "overview"; renderInspector(); });
$("prompt-tab").addEventListener("click", () => { inspectorTab = "prompt"; renderInspector(); });
$("step-agent").addEventListener("click", () => execute("agent"));
$("step-round").addEventListener("click", () => execute("round"));
$("run").addEventListener("click", () => {
    if (running) {
        pauseRequested = true;
        render();
    }
    else
        execute("all");
});
$("back-live").addEventListener("click", () => { stopReplay(); viewRound = null; selectedDecision = null; render(); });
$("replay").addEventListener("click", () => {
    if (replayTimer) {
        stopReplay();
        render();
        return;
    }
    viewRound = 0;
    selectedDecision = null;
    render();
    if (session.round <= 1)
        return;
    replayTimer = setInterval(() => {
        if (viewRound >= session.round - 1) {
            stopReplay();
            render();
            return;
        }
        viewRound++;
        render();
    }, 1500);
    render();
});
$("agent-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const agent = { name: $("agent-name").value.trim(), model: $("agent-model").value, temperature: Number($("agent-temperature").value), max_tokens: Number($("agent-tokens").value), instructions: $("agent-instructions").value.trim() };
    if (!agent.name)
        return;
    const next = agents.map(a => ({ ...a }));
    if (editingAgent === null)
        next.push({ ...agent, id: next.length });
    else
        next[editingAgent] = { ...agent, id: editingAgent };
    $("seat-agent").disabled = true;
    try {
        await newSession(next);
        $("agent-dialog").close();
        selectedAgent = editingAgent ?? agents.length - 1;
        render();
    }
    catch (error) {
        $("agent-test-result").textContent = error.message;
        $("agent-test-result").classList.add("error");
        $("agent-test-result").hidden = false;
    }
    finally {
        $("seat-agent").disabled = false;
    }
});
$("test-agent").addEventListener("click", async () => {
    if (!$("agent-model").value)
        return;
    $("test-agent").disabled = true;
    $("seat-agent").disabled = true;
    $("agent-test-result").hidden = false;
    $("agent-test-result").classList.remove("error");
    $("agent-test-result").textContent = "Sending a test prompt to this model…";
    try {
        const result = await api("test-agent", { model: $("agent-model").value, temperature: Number($("agent-temperature").value), max_tokens: Number($("agent-tokens").value) });
        $("agent-test-result").textContent = `${result.valid ? "Valid decision" : "Connected, but decision format is invalid"} · ${Number(result.latency_s).toFixed(2)} s · ${result.reply}`;
        $("agent-test-result").classList.toggle("error", !result.valid);
    }
    catch (error) {
        $("agent-test-result").textContent = error.message;
        $("agent-test-result").classList.add("error");
    }
    finally {
        $("test-agent").disabled = false;
        $("seat-agent").disabled = false;
    }
});
$("config-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
        const updated = { ...config, n_rounds: Number($("config-rounds").value), seed: Number($("config-seed").value), start_price: Number($("config-price").value), impact: Number($("config-impact").value), start_cash: Number($("config-cash").value), start_units: Number($("config-units").value), observation: $("config-observation").value };
        const news = JSON.parse($("config-news").value);
        if (!Array.isArray(news) || news.some(n => !n || !Number.isInteger(n.round) || n.round < 0 || n.round > 999 || typeof n.text !== "string" || !n.text.trim()))
            throw new Error("News must be a JSON list. Every announcement needs text and an integer round from 0 to 999.");
        const updatedScenario = { ...scenario, start_price: updated.start_price, n_rounds: updated.n_rounds, news };
        const name = $("experiment-name").value.trim();
        await newSession(agents, updated, updatedScenario, name);
        $("config-dialog").close();
        render();
    }
    catch (error) {
        $("config-error").textContent = error.message;
        $("config-error").hidden = false;
    }
});
$("save-session").addEventListener("click", async () => {
    try {
        const result = await api("save", {});
        downloadSession(result.session);
        toast(`Session saved to ${result.path}`);
    }
    catch (error) {
        showError(error);
    }
});
$("load-session").addEventListener("click", () => $("session-file").click());
$("session-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file)
        return;
    try {
        if (file.size > 32 * 1024 * 1024)
            throw new Error("Choose a session file smaller than 32 MiB.");
        const payload = JSON.parse(await file.text());
        busy = true;
        render();
        const result = await api("load", { session: payload });
        acceptSession(result);
        viewRound = null;
        stopReplay();
        toast("Session restored. Replay it or continue where you left off.");
    }
    catch (error) {
        showError(error);
    }
    finally {
        busy = false;
        event.target.value = "";
        render();
    }
});
async function init() {
    try {
        boot = await api("bootstrap");
        config = { ...boot.config };
        scenario = structuredClone(boot.scenario);
        const help = boot.help || {};
        $("studio-link").href = help.program_url || help.url;
        $("studio-docs").href = help.server_docs_url || help.connection_url;
        try {
            acceptSession(await api("session"));
            toast("Your active table is ready.");
        }
        catch (error) { /* No active session on a fresh server. */ }
        render();
        await checkConnection();
        setInterval(syncSession, 1000);
    }
    catch (error) {
        showError(error);
        $("connection-label").textContent = "Workbench unavailable";
    }
}
init();
