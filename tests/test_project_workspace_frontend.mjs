import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const registrations = new Map();
const context = { Component: class {}, onWillStart() {}, proxy: x => x, useProps: () => ({}),
    registry: { category: () => ({ add: (key, value) => registrations.set(key, value) }) },
    useService() {}, standardActionServiceProps: {}, localization: { code: "en_US" },
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: { teal: "#146e65", orange: "#d97706", red: "#b42318", slate: "#64748b" },
    _t: (text, ...args) => args.reduce((value, arg) => value.replace("%s", arg), text), Intl };
vm.createContext(context);
const source = fs.readFileSync(new URL("../addons/jakh_operations/static/src/project_workspace.js", import.meta.url), "utf8");
vm.runInContext(source.replace(/^import .*;$/gm, "").replace(/export /g, "") + "\nthis.View = ProjectWorkspace;", context);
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
