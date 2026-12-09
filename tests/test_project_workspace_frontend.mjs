import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import { withReorder } from "./reorder_context.mjs";

const registrations = new Map();
const context = { Component: class {}, onWillStart() {}, onPatched() {}, onWillUnmount() {}, proxy: x => x, useProps: () => ({}),

    registry: { category: () => ({ add: (key, value) => registrations.set(key, value) }) },
    useService() {}, standardActionServiceProps: {}, localization: { code: "en_US" },
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: { teal: "#146e65", orange: "#d97706", red: "#b42318", slate: "#64748b" },
    _t: (text, ...args) => args.reduce((value, arg) => value.replace("%s", arg), text), Intl };
vm.createContext(context); withReorder(context);
const source = fs.readFileSync(new URL("../addons/jakh_operations/static/src/project_workspace.js", import.meta.url), "utf8");
vm.runInContext(source.replace(/^import .*;$/gm, "").replace(/export /g, "") + "\nthis.View = ProjectWorkspace; this.reportOrder = reportOrder; this.moveReport = moveReport; this.REPORTS = WORKSPACE_REPORTS;", context);
assert.equal(registrations.get("jakh_project_workspace"), context.View);
// Native client-action routes preserve active_id through reload/language changes.
for (const action of [{params:{project_id:12}}, {params:{active_id:12},context:{active_id:12}}]) {
    const restored = new context.View(); restored.props = { action }; restored.setup();
    assert.equal(restored.projectId,12);
}
const view = new context.View();
view.state.data = { currency: "AED", has_basis: false };
assert.equal(view.money(null), "Not available");
assert.notEqual(view.money(0), "Not available");
assert.match(view.explanation, /before interpreting/);
view.state.data = { currency: "AED", has_basis: true, margin_movement: -250, certified_not_billed: 400, wip: { available: false } };
assert.match(view.explanation, /250/);
view.question("billing");
assert.match(view.explanation, /not cash due/);
view.question("wip");
assert.match(view.explanation, /not assumed to be zero/);

let called = 0;
view.orm = { call() { called++; return Promise.resolve({ currency: "AED" }); } };
view.projectId = false;
await view.load();
assert.equal(called, 0);
assert.ok(view.state.error);

view.projectId = 12;
const pending = [];
view.orm = { call(model, method, ids) {
    assert.equal(model, "project.project");
    assert.equal(method, "get_jakh_project_workspace");
    assert.equal(ids[0][0], 12);
    return new Promise(resolve => pending.push(resolve));
} };
const first = view.load();
const second = view.load();
pending[1]({ currency: "AED", project: "latest" }); await second;
pending[0]({ currency: "AED", project: "old" }); await first;
assert.equal(view.state.data.project, "latest");
assert.equal(view.state.loading, false);

const opened = [];
view.action = { doAction: action => opened.push(action) };
view.open({ action: { domain: [["company_id", "=", 3]] } });
assert.equal(opened.length, 1);
view.state.loading = true;
view.open({ action: {} });
assert.equal(opened.length, 1);
console.log("Project overview: unavailable data, honest explanations, scoped calls, refresh races and navigation passed");

// Alert state comes only from scoped pending queues, stale forecasts or an actual loss.
view.state.loading = false;
view.state.data = {currency:'AED',currency_digits:2,tasks:[],cards:[],sources:[],stale_count:0};
assert.equal(view.needsAttention,false);
view.state.data.tasks = [{label:'Pending application',count:1,action:{res_model:'jakh.payment.certificate'}}];
assert.equal(view.needsAttention,true);
view.state.data.tasks=[];
view.state.data.stale_count=4;
assert.equal(view.needsAttention,true);
view.state.data.stale_count=0;
view.state.data.cards=[{key:'forecast_margin',value:-1}];
assert.equal(view.needsAttention,true);
view.state.data.cards=[{key:'forecast_margin',value:null}];
assert.equal(view.needsAttention,false);
assert.equal(view.amount(32149946.4),'32,149,946.40');
context.localization.code='ar_001';
assert.equal(view.amount(32149946.4),new Intl.NumberFormat('ar-001',{minimumFractionDigits:2,maximumFractionDigits:2}).format(32149946.4));
assert.equal(view.amount(null),'Not available');
context.localization.code='en_US';
const forecastAction={res_model:'jakh.project.forecast',domain:[['project_id','=',12]]};
view.state.data.sources=[{action:forecastAction}];
view.reviewForecasts();
assert.equal(opened.at(-1),forecastAction);
console.log('Project overview: pending/loss/stale alerts, exact bilingual amounts and forecast navigation passed');

// Report order: each user's own order comes with the overview and is saved on the user; unknown keys are dropped.
const standard = [...context.REPORTS.map(report => report.key)];
assert.deepEqual([...context.reportOrder(null)], standard);
assert.deepEqual([...context.reportOrder("broken")], standard);
const saved = context.reportOrder(["wip", "ghost", "wip", "todo"]);
assert.deepEqual([...saved.slice(0, 2)], ["wip", "attention"]); assert.deepEqual(["todo", "status", "costs"].map(k => saved.indexOf(k) - saved.indexOf("todo")), [0, 1, 2]); assert.equal(saved.length, standard.length);
assert.equal(new Set(saved).size, standard.length);
assert.deepEqual([...context.moveReport(["a", "b", "c"], "a", 1)], ["b", "a", "c"]);
assert.deepEqual([...context.moveReport(["a", "b", "c"], "c", 0)], ["c", "a", "b"]);
assert.deepEqual([...context.moveReport(["a", "b", "c"], "x", 0)], ["a", "b", "c"]);

const saves = [];
const ordered = new context.View(); ordered.props = { action: { params: { project_id: 12 } } }; ordered.setup();
assert.deepEqual([...ordered.state.order], standard);
ordered.orm = { call(model, method, args) {
    if (method === "get_jakh_project_workspace") return Promise.resolve({ currency: "AED", page: {}, report_order: ["wip", "todo"] });
    assert.equal(model, "project.project"); assert.equal(method, "set_jakh_workspace_order");
    saves.push(args[0]); return Promise.resolve(true);
} };
await ordered.load();
assert.deepEqual([...ordered.state.order.slice(0, 2)], ["wip", "attention"]);
ordered.state.order = standard;
assert.equal(ordered.customLayout, false);
// Without the project page only the general reports are listed.
ordered.state.data = { currency: "AED" };
assert.ok(ordered.reports.every(report => !["todo", "status", "costs", "lines", "billing", "links", "wip"].includes(report.key)));
ordered.state.data = { currency: "AED", page: {} };
assert.equal(ordered.reports.length, standard.length);
const keyEvent = (key, rtl = false) => ({ key, preventDefault() { this.prevented = true; },
    currentTarget: { closest: selector => selector.includes("rtl") ? (rtl ? {} : null) : null } });
let event = keyEvent("ArrowDown");
ordered.onHandleKey(event, "todo");
assert.ok(event.prevented);
assert.deepEqual([...ordered.state.order.slice(0, 2)], ["status", "todo"]);
assert.equal(ordered.customLayout, true);
await ordered.saving;
assert.deepEqual([...saves.at(-1)], [...ordered.state.order]);
assert.equal(ordered.state.announcement, "Your to-do is now report 2 of 13.");
ordered.onHandleKey(keyEvent("ArrowLeft", true), "todo");   // Arabic: left moves later
assert.equal(ordered.state.order[2], "todo");
ordered.onHandleKey(keyEvent("Home"), "todo");
assert.equal(ordered.state.order[0], "todo");
ordered.onHandleKey(keyEvent("ArrowUp"), "todo");           // already first: nothing moves
assert.equal(ordered.state.order[0], "todo");
ordered.onHandleKey(keyEvent("End"), "status");
assert.equal(ordered.state.order.at(-1), "status");
await ordered.saving;
assert.deepEqual([...saves.at(-1)], [...ordered.state.order]);
ordered.resetLayout();
assert.deepEqual([...ordered.state.order], standard);
await ordered.saving;
assert.deepEqual([...saves.at(-1)], []);   // the standard order is stored as empty
// A failed save warns instead of silently pretending the order is kept.
const warnings = [];
ordered.notification = { add: (message, options) => warnings.push([message, options.type]) };
ordered.orm = { call: () => Promise.reject(new Error("offline")) };
ordered.onHandleKey(keyEvent("ArrowDown"), "todo");
await ordered.saving;
assert.equal(warnings.length, 1); assert.equal(warnings[0][1], "warning");
console.log("Project overview: per-user report order from the server, keyboard moves (incl. right to left), saving, reset and failed saves passed");
