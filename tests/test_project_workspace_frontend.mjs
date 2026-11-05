import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const registrations = new Map();
const context = { Component: class {}, onWillStart() {}, proxy: x => x, useProps: () => ({}),
    registry: { category: () => ({ add: (key, value) => registrations.set(key, value) }) },
    useService() {}, standardActionServiceProps: {}, localization: { code: "en_US" },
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
