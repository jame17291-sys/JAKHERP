import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const registrations = new Map();
const services = {};
const scope = { Component: class {}, useProps: () => ({}), standardFieldProps: {},
    registry: { category: () => ({ add: (key, value) => registrations.set(key, value) }) },
    useService: name => services[name], _t: text => text };
vm.createContext(scope);
const source = fs.readFileSync(new URL("../addons/jakh_core/static/src/journey.js", import.meta.url), "utf8");
vm.runInContext(source.replace(/^import .*;$/gm, "").replace(/export /g, "") + "\nthis.View = JakhJourney;", scope);
assert.equal(registrations.get("jakh_journey").component, scope.View);

const calls = [];
services.action = { doActionButton: async params => calls.push(params) };
const view = new scope.View();
view.setup();
let saves = 0;
const record = { resModel: "project.project", resId: 11, isDirty: false,
    context: { lang: "ar_001", allowed_company_ids: [2], search_default_project_id: 11 },
    save: async () => { saves++; return true; } };
view.props = { name: "jakh_journey", record };
for (const key of ["tender", "estimate", "contract", "mobilisation", "budget", "procurement", "progress", "cost"]) {
    await view.open({ key });
    const params = calls.at(-1);
    assert.equal(params.type, "object");
    assert.equal(params.name, "action_jakh_journey");
    assert.equal(params.resModel, record.resModel);
    assert.equal(params.resId, record.resId);
    assert.deepEqual(Array.from(params.resIds), [11]);
    assert.deepEqual(JSON.parse(params.args), [key]);
    assert.deepEqual(JSON.parse(JSON.stringify(params.context)), record.context);
    assert.notEqual(params.context, record.context, "native action processing must not mutate the source record context");
}
assert.equal(saves, 0);
record.isDirty = true;
await view.open({ key: "budget" });
assert.equal(saves, 1);
record.save = async () => false;
const count = calls.length;
await view.open({ key: "budget" });
assert.equal(calls.length, count, "do not navigate when validation refuses the save");
record.resId = false;
await view.open({ key: "budget" });
assert.equal(calls.length, count, "do not dispatch unsaved records");
record.resId = 15;
record.isDirty = false;
record.resModel = "crm.lead";
await view.open({ key: "award" });
assert.equal(calls.at(-1).resModel, "crm.lead");

// Exercise the pinned framework's real button dispatcher, not just our mock.
// Its call_button endpoint supplies clean_action, unlike the former ORM path.
if (process.env.JAKH_NATIVE_SOURCE) {
    const native = fs.readFileSync(process.env.JAKH_NATIVE_SOURCE + "/odoo/addons/web/static/src/webclient/actions/action_plugin.js", "utf8");
    const begin = native.indexOf("    async function doActionButton(");
    const end = native.indexOf("\n    /**", begin);
    assert.ok(begin >= 0 && end > begin);
    const opened = [];
    const nativeScope = {
        EMBEDDED_ACTIONS_CTX_KEYS: [], CTX_KEY_REGEX: /^(default_|search_default_|group_by)/,
        makeContext: parts => Object.assign({}, ...parts.filter(Boolean)), exprToBoolean: Boolean,
        keepLast: { add: promise => promise },
        rpc: async (route, request) => {
            assert.match(route, /^\/web\/dataset\/call_button\//);
            assert.equal(request.method, "action_jakh_journey");
            assert.equal(request.args[0][0], 11);
            assert.equal(request.kwargs.context.lang, "ar_001");
            // This is the clean_action response contract (verified separately
            // against the pinned Python controller in test_journey_actions.py).
            return { type: "ir.actions.act_window", res_model: "jakh.wbs",
                views: [[false, "list"], [false, "form"]], domain: [["project_id", "=", 11]], context: {create: false} };
        },
        doAction: async action => { action.views.map(view => view[1]); opened.push(action); },
    };
    vm.createContext(nativeScope);
    vm.runInContext(native.slice(begin, end) + "\nthis.dispatch = doActionButton;", nativeScope);
    await nativeScope.dispatch(calls[4]);
    assert.equal(opened.length, 1);
    assert.equal(opened[0].context.search_default_project_id, undefined);
    assert.equal(opened[0].context.create, false);
    assert.equal(opened[0].context.allowed_company_ids[0], 2);
    assert.equal(opened[0].domain[0][2], 11);
    console.log("Pinned native button dispatcher: route, views, company/language context and destination domain passed");
}
console.log("Workflow cards: all eight destinations, CRM, validation and unsaved-record guards passed");
