// Controller checks without browser dependencies; these do not check visual layout.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const root = path.join(__dirname, "..");
const html = readFileSync(path.join(root, "web/index.html"), "utf8");
const source = readFileSync(path.join(root, "web/app.js"), "utf8");
const defaultConfig = {
    n_rounds: 4, seed: 42, start_price: 100, start_cash: 1000, start_units: 10,
    impact: 0.5, temperature: 0.7, max_tokens: 120, observation: "individual",
    base_url: "local", context_version: 2
};
const defaultScenario = {
    instrument: "Test instrument", news: [{ round: 0, date: "2026-01-01", text: "Public news" }]
};
const idle = { busy: false, agent: null, started_at: null };
const decode = value => value.replace(/&quot;/g, '"').replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

async function harness() {
    const elements = new Map();
    const documentListeners = new Map();
    const timers = new Map();
    let timerId = 0;

    function element(id, tag = "div", attributes = "") {
        if (elements.has(id)) return elements.get(id);
        let markup = "";
        const classes = new Set();
        const result = {
            id, tagName: tag.toUpperCase(), value: "", textContent: "", listeners: {},
            hidden: /\bhidden\b/.test(attributes), disabled: false, open: false,
            classList: {
                add(...names) { names.forEach(name => classes.add(name)); },
                remove(...names) { names.forEach(name => classes.delete(name)); },
                contains(name) { return classes.has(name); },
                toggle(name, force) {
                    const enabled = force ?? !classes.has(name);
                    if (enabled) classes.add(name); else classes.delete(name);
                    return enabled;
                }
            },
            style: { setProperty() {}, removeProperty() {} },
            setAttribute(name, value) { this[name] = value; },
            showModal() { this.open = true; }, close() { this.open = false; }, focus() {},
            addEventListener(type, fn) { this.listeners[type] = fn; },
            querySelectorAll() { return []; },
            getBoundingClientRect() { return { left: 0, right: 100, top: 0, bottom: 100 }; },
            get innerHTML() { return markup; },
            set innerHTML(value) {
                markup = value;
                register(value);
                for (const match of value.matchAll(/<textarea\b[^>]*\bid="([^"]+)"[^>]*>([\s\S]*?)<\/textarea>/g)) {
                    elements.get(match[1]).value = decode(match[2]);
                }
            }
        };
        elements.set(id, result);
        return result;
    }
    function register(markup) {
        for (const match of markup.matchAll(/<([\w-]+)\b([^>]*\bid="([^"]+)"[^>]*)>/g)) {
            element(match[3], match[1], match[2]);
        }
    }
    register(html);
    const document = {
        getElementById(id) { assert.ok(elements.has(id), `Missing rendered element ${id}`); return elements.get(id); },
        querySelectorAll(selector) {
            return selector === "dialog" ? [...elements.values()].filter(node => node.tagName === "DIALOG") : [];
        },
        addEventListener(type, fn) { documentListeners.set(type, fn); }
    };

    let active = null, execution = { ...idle }, sessionNumber = 0;
    let nextConflict = false, nextFailure = false;
    let stepGate = null, sessionGate = null, pauseOnStep = false;
    const requests = [];
    const snapshot = () => structuredClone({ ...active, execution });
    const messages = (agent = active?.next_agent ?? 0, override = null) => [
        { role: "system", content: override ?? "System instruction for the test" },
        { role: "user", content: JSON.stringify({ instrument: defaultScenario.instrument,
            round: active?.round ?? 0, prices: active?.price_history ?? [100], cash: 1000,
            units: 10, others_last: ["hold"], news: ["Public news"], market_history: [] }) + "\n/no_think" }
    ];
    function commitStep(override = null) {
        const agent = active.next_agent;
        active.decisions.push({ agent, round: active.round, action: "hold", executed_action: null,
            valid: true, reason: `Reason from agent ${agent} in round ${active.round}`,
            raw: '{"action":"hold","reason":"Wait"}', messages: messages(agent, override),
            latency_s: 0.1, price: 100, cash: 1000, units: 10 });
        active.next_agent++;
        if (active.next_agent === active.agents.length) {
            active.decisions.slice(-active.agents.length).forEach(decision => { decision.executed_action = "hold"; });
            active.round++;
            active.next_agent = 0;
            active.price_history.push(100);
        }
        active.completed = active.round === active.config.n_rounds;
        active.last_actions = active.agents.map(() => "hold");
        execution = { ...idle };
    }
    const context = vm.createContext({ document, structuredClone, console,
        setTimeout(fn) { const id = ++timerId; timers.set(id, fn); return id; },
        clearTimeout(id) { timers.delete(id); },
        setInterval(fn) { const id = ++timerId; timers.set(id, fn); return id; },
        clearInterval(id) { timers.delete(id); },
        fetch: async (url, options = {}) => {
            const body = JSON.parse(options.body || "{}");
            requests.push({ url, body, method: options.method });
            let value, status = 200;
            switch (url) {
                case "/api/bootstrap":
                    value = { config: defaultConfig, scenario: defaultScenario,
                        help: { program_url: "local", server_docs_url: "local" } }; break;
                case "/api/connection": value = { connected: true, models: ["test-model"] }; break;
                case "/api/session":
                    value = active ? snapshot() : { error: "No active session" };
                    status = active ? 200 : 404;
                    if (sessionGate) await sessionGate;
                    break;
                case "/api/sessions":
                    active = { id: `test-${++sessionNumber}`, name: body.name, config: body.config,
                        scenario: body.scenario, agents: body.agents, round: 0, next_agent: 0,
                        price: 100, price_history: [100], portfolios: body.agents.map(() => ({ cash: 1000, units: 10 })),
                        decisions: [], last_actions: body.agents.map(() => "hold"), completed: false };
                    execution = { ...idle }; value = snapshot(); break;
                case "/api/preview": value = { messages: messages(body.agent, body.prompt_override), execution }; break;
                case "/api/step":
                    assert.equal(body.session_id, active.id, "Steps identify the session they advance");
                    assert.equal(body.decision_count, active.decisions.length, "Steps guard their expected position");
                    if (nextConflict) {
                        nextConflict = false;
                        status = 409;
                        value = { error: "A request is already running", state: snapshot(), execution };
                        break;
                    }
                    if (nextFailure) {
                        nextFailure = false;
                        status = 502;
                        value = { error: "Local model request failed", state: snapshot(), execution };
                        break;
                    }
                    execution = { busy: true, agent: active.next_agent, started_at: new Date().toISOString() };
                    if (stepGate) await stepGate;
                    commitStep(body.prompt_override);
                    if (pauseOnStep) vm.runInContext("pauseRequested=true", context);
                    value = snapshot(); break;
                default: throw new Error(`Unexpected request: ${url}`);
            }
            return { ok: status < 400, status, json: async () => structuredClone(value) };
        }
    });
    const evaluate = code => vm.runInContext(code, context);
    await evaluate(source);
    return {
        elements, requests, evaluate, get state() { return snapshot(); },
        steps() { return requests.filter(request => request.url === "/api/step"); },
        async create(agents = 2) {
            const roster = Array.from({ length: agents }, (_, id) => ({ id, name: `Agent ${id}`,
                model: "test-model", temperature: 0.7, max_tokens: 120, instructions: "" }));
            await evaluate(`newSession(${JSON.stringify(roster)})`);
        },
        setPauseOnStep(value) { pauseOnStep = value; },
        blockStep() {
            let release;
            stepGate = new Promise(resolve => { release = resolve; });
            return () => { stepGate = null; release(); };
        },
        blockSessionRead() {
            let release;
            sessionGate = new Promise(resolve => { release = resolve; });
            return () => { sessionGate = null; release(); };
        },
        conflictWhileBusy() {
            nextConflict = true;
            execution = { busy: true, agent: active.next_agent, started_at: new Date().toISOString() };
        },
        failNextStep() { nextFailure = true; },
        completeExternalStep() { commitStep(); },
        async clickAction(dataset) {
            const node = { dataset, disabled: false, closest() { return this; } };
            await documentListeners.get("click")({ target: node });
        }
    };
}

test("draft naming, round stepping and replay retain their state", async () => {
    const page = await harness();
    page.evaluate("openConfig()");
    page.elements.get("experiment-name").value = "Named before the first seat";
    await page.elements.get("config-form").listeners.submit({ preventDefault() {} });
    assert.equal(page.state.name, "Named before the first seat");
    for (let index = 0; index < 2; index++) {
        page.evaluate("openAgent()");
        page.elements.get("agent-model").value = "test-model";
        page.elements.get("agent-instructions").value = `Perspective ${index}`;
        await page.elements.get("agent-form").listeners.submit({ preventDefault() {} });
    }
    assert.equal(page.state.name, "Named before the first seat");
    assert.equal(page.state.agents.length, 2);
    assert.equal(page.state.agents[0].instructions, "Perspective 0");
    await page.evaluate("execute('agent')");
    assert.equal(page.state.next_agent, 1);
    assert.equal(page.state.round, 0);
    await page.evaluate("execute('round')");
    assert.equal(page.steps().length, 2, "Next round finishes a partially collected round");
    assert.equal(page.state.round, 1);
    page.setPauseOnStep(true);
    await page.evaluate("execute('all')");
    assert.equal(page.steps().length, 3, "Pause stops after the in-flight response");
    const beforeReplay = page.steps().length;
    await page.elements.get("replay").listeners.click();
    assert.equal(page.steps().length, beforeReplay, "Replay never asks the model again");
    assert.equal(page.evaluate("viewRound"), 0);
});

test("agent selection keeps the latest settled decision and an explicitly chosen older call", async () => {
    const page = await harness();
    await page.create();
    await page.evaluate("execute('round')");
    page.evaluate("selectedAgent=0;selectedDecision=null;viewRound=null");
    assert.equal(page.evaluate("viewedDecision().round"), 0, "Latest decision remains visible in the new round");
    page.evaluate("selectedDecision=0");
    await page.evaluate("execute('round')");
    assert.equal(page.evaluate("viewedDecision().round"), 0, "New steps do not replace an explicitly inspected old call");
    assert.equal(page.evaluate("selectedDecision"), 0);
    const beforeInspect = page.steps().length;
    await page.evaluate("openAgentInspector(0,0)");
    assert.equal(page.elements.get("agent-inspector").open, true);
    const markup = page.elements.get("call-main").innerHTML;
    assert.match(markup, /Reason from agent 0 in round 0/);
    assert.match(markup, /System instruction for the test/);
    assert.match(markup, /Public news/);
    assert.match(markup, /Raw model response/);
    assert.equal(page.steps().length, beforeInspect, "Recorded-call inspection is read-only");
});

test("prompt preview targets the next agent without advancing the market", async () => {
    const page = await harness();
    await page.create();
    await page.evaluate("selectedAgent=1;inspectorTab='prompt';renderPrompt()");
    const preview = page.requests.filter(request => request.url === "/api/preview").at(-1);
    assert.equal(preview.body.agent, 0);
    assert.equal(page.steps().length, 0);
    assert.equal(page.state.round, 0);
});

test("polling preserves selected calls and an unsent prompt draft", async () => {
    const page = await harness();
    await page.create();
    await page.evaluate("execute('round')");
    page.evaluate('selectedAgent=0;selectedDecision=0;promptOverride="Unsent custom instruction"');
    await page.evaluate("syncSession()");
    assert.equal(page.evaluate("selectedDecision"), 0);
    assert.equal(page.evaluate("promptOverride"), "Unsent custom instruction");
    page.completeExternalStep();
    await page.evaluate("syncSession()");
    assert.equal(page.evaluate("selectedDecision"), 0);
    assert.equal(page.evaluate("promptOverride"), "Unsent custom instruction");
});

test("a second execute while a model call is pending sends no extra step", async () => {
    const page = await harness();
    await page.create();
    const release = page.blockStep();
    const pending = page.evaluate("execute('agent')");
    await page.evaluate("execute('agent')");
    assert.equal(page.steps().length, 1);
    assert.equal(page.state.decisions.length, 0);
    await page.evaluate('api("preview", {agent:1})');
    assert.equal(page.steps().length, 1, "Inspection during generation cannot enqueue a step");
    release();
    await pending;
    assert.equal(page.state.decisions.length, 1);
    assert.equal(page.evaluate("isBusy()"), false);
});

test("an external pending-step conflict recovers through status sync without a red error", async () => {
    const page = await harness();
    await page.create();
    page.conflictWhileBusy();
    await page.evaluate("execute('agent')");
    assert.equal(page.steps().length, 1, "A conflict is not automatically retried");
    assert.equal(page.elements.get("notice").hidden, true);
    assert.equal(page.evaluate("isBusy()"), true);
    assert.equal(page.elements.get("step-agent").disabled, true);
    page.completeExternalStep();
    await page.evaluate("syncSession()");
    assert.equal(page.evaluate("isBusy()"), false);
    assert.equal(page.elements.get("step-agent").disabled, false);
    await page.evaluate("execute('agent')");
    assert.equal(page.steps().length, 2);
    assert.equal(page.steps()[1].body.decision_count, 1);
    assert.equal(page.state.round, 1);
});

test("a delayed poll cannot roll back a completed local decision", async () => {
    const page = await harness();
    await page.create();
    const release = page.blockSessionRead();
    const polling = page.evaluate("syncSession()");
    await page.evaluate("execute('agent')");
    assert.equal(page.evaluate("session.decisions.length"), 1);
    release();
    await polling;
    assert.equal(page.evaluate("session.decisions.length"), 1,
        "A read started before the response must not replace its newer committed state");
});

test("a delayed poll cannot replace a newly created local session", async () => {
    const page = await harness();
    await page.create();
    const release = page.blockSessionRead();
    const polling = page.evaluate("syncSession()");
    await page.create();
    const currentId = page.evaluate("session.id");
    release();
    await polling;
    assert.equal(page.evaluate("session.id"), currentId,
        "A response requested for the previous table must not restore that old table");
});

test("a failed model call leaves the pending agent usable for a manual retry", async () => {
    const page = await harness();
    await page.create();
    page.failNextStep();
    await page.evaluate("execute('agent')");
    assert.equal(page.state.decisions.length, 0);
    assert.equal(page.state.next_agent, 0);
    assert.equal(page.evaluate("isBusy()"), false);
    assert.equal(page.elements.get("step-agent").disabled, false);
    assert.equal(page.elements.get("notice").hidden, false);
    assert.match(page.elements.get("notice").innerHTML, /Local model request failed/);
    await page.evaluate("execute('agent')");
    assert.equal(page.state.decisions.length, 1);
    assert.equal(page.steps().length, 2);
    assert.equal(page.elements.get("notice").hidden, true);
});

test("flat-price explanations distinguish holds, balanced orders, zero impact and invalid replies", async () => {
    const page = await harness();
    await page.create();
    function settlement(actions, impact = 0.5, invalidAgent = null) {
        const fixture = {
            round: 1, price_history: [100, 100],
            decisions: actions.map((action, agent) => ({
                round: 0, agent, action, executed_action: action, valid: agent !== invalidAgent
            }))
        };
        return page.evaluate(`session={...session,...${JSON.stringify(fixture)}};
            config.impact=${impact};viewRound=null;settlementMarkup()`);
    }

    const holds = settlement(["hold", "hold"]);
    assert.match(holds, /Every executed decision was HOLD/);
    assert.doesNotMatch(holds, /invalid|balanced|impact is zero/i);

    const balanced = settlement(["buy", "sell"]);
    assert.match(balanced, /Buy and sell orders balanced/);
    assert.match(balanced, /1 buy \/ 0 hold \/ 1 sell/);

    const zeroImpact = settlement(["buy", "hold"], 0);
    assert.match(zeroImpact, /Price impact is zero/);
    assert.doesNotMatch(zeroImpact, /balanced|Every executed decision was HOLD/);

    const invalid = settlement(["hold", "hold"], 0.5, 0);
    assert.match(invalid, /replies were invalid and converted to HOLD/);
    assert.equal(page.steps().length, 0, "Settlement inspection never issues model calls");
});
