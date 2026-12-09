/** Drag-and-drop boxes on every dashboard (9 December 2026): the shared helper (jakh_core/static/src/reorder.js) and
 * the home apps, area cards, report hub topics and role-centre sections, with native-boundary stubs. */
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import { withReorder } from "./reorder_context.mjs";

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), "utf8");
const strip = (source) => source.replace(/^import .*;$/gm, "").replace(/^export /gm, "");
const plain = (value) => JSON.parse(JSON.stringify(value));
const eq = (actual, expected, message) => assert.deepEqual(plain(actual), expected, message);
const translate = (text, ...args) => args.reduce((value, arg) => value.replace("%s", arg), text);

// ------------------------------------------------------------------ pure order helpers
const base = withReorder({ _t: translate });
assert.deepEqual(plain(base.orderKeys(["c", "x", "a", "c"], ["a", "b", "c"])), ["c", "a", "b"], "unknown and repeated keys dropped, new key after its neighbour");
assert.deepEqual(plain(base.orderKeys(undefined, ["a", "b"])), ["a", "b"]);
assert.deepEqual(plain(base.orderKeys(["b"], ["a", "b", "c"])), ["a", "b", "c"]);
assert.deepEqual(plain(base.moveKey(["a", "b", "c"], "a", 2)), ["b", "c", "a"]);
assert.deepEqual(plain(base.moveKey(["a", "b", "c"], "z", 0)), ["a", "b", "c"]);
assert.equal(base.sameOrder(["a"], ["a"]), true);

// ------------------------------------------------------------------ pointer drag (document listeners, Escape)
const listeners = {};
const boxes = {};
const rootElement = { scrollTop: 0, closest: () => null, getBoundingClientRect: () => ({ top: 0, bottom: 800 }) };
for (const key of ["a", "b", "c"]) {
    boxes[key] = { dataset: { reorderKey: key }, closest(selector) { return selector === "[data-reorder-key]" ? this : rootElement; } };
}
const dragContext = withReorder({ _t: translate, window: { innerHeight: 800 },
    document: { addEventListener: (type, fn) => { listeners[type] = fn; }, removeEventListener: (type) => { delete listeners[type]; },
        elementFromPoint: (x) => boxes[x] }, requestAnimationFrame: () => 1, cancelAnimationFrame() {} });
let order = ["a", "b", "c"];
const commits = [];
const announced = [];
const drag = new dragContext.Reorder({ root: ".group", order: () => order, preview: (next) => { order = next; },
    commit: (next) => { commits.push(plain(next)); order = next; }, title: (key) => key.toUpperCase(),
    announce: (text) => announced.push(text), dragging() {} });
const handle = { closest: () => rootElement };
drag.startDrag({ button: 0, pointerId: 7, clientY: 10, currentTarget: handle, preventDefault() {} }, "a");
assert.ok(listeners.pointermove && listeners.pointerup && listeners.keydown, "listeners sit on the document while dragging");
listeners.pointermove({ pointerId: 7, clientX: "c", clientY: 300 });
assert.deepEqual(plain(order), ["b", "c", "a"], "the box follows the pointer");
listeners.pointermove({ pointerId: 7, clientX: "c", clientY: 310 });
assert.deepEqual(plain(order), ["b", "c", "a"], "it does not swing back while the pointer stays on the same box");
listeners.pointerup({ pointerId: 7, type: "pointerup" });
assert.deepEqual(commits, [["b", "c", "a"]], "a drop saves once");
assert.equal(announced.at(-1), "A is now in place 3 of 3.");
assert.equal(listeners.pointermove, undefined, "listeners are removed after the drop");
drag.startDrag({ button: 0, pointerId: 8, clientY: 10, currentTarget: handle, preventDefault() {} }, "a");
listeners.pointermove({ pointerId: 8, clientX: "b", clientY: 20 });
listeners.keydown({ key: "Escape", preventDefault() {} });
assert.deepEqual(plain(order), ["b", "c", "a"], "Escape puts the boxes back");
assert.equal(commits.length, 1, "a cancelled drag saves nothing");
drag.startDrag({ button: 2, pointerId: 9, clientY: 10, currentTarget: handle, preventDefault() {} }, "a");
assert.equal(listeners.pointermove, undefined, "only the main button drags");

// ------------------------------------------------------------------ home, areas and report hub (home.js)
const calls = [];
const warnings = [];
let failSaves = false;
const services = {
    orm: { call: async (model, method, args) => { if (failSaves) throw new Error("offline"); calls.push([model, method, plain(args)]); return true; } },
    notification: { add: (message, options) => warnings.push([message, options.type]) },
};
const apps = [{ id: 1, xmlid: "jakh_core.menu_projects", name: "Projects" }, { id: 2, xmlid: "jakh_core.menu_finance", name: "Finance" },
    { id: 3, xmlid: "", name: "Untitled" }];
const area = { id: 9, xmlid: "jakh_core.menu_area", name: "Area", childrenTree: [
    { id: 10, xmlid: "jakh_core.menu_a", name: "Alpha", actionID: 1 }, { id: 11, xmlid: "jakh_core.menu_b", name: "Beta", actionID: 2 },
    { id: 12, xmlid: "jakh_core.menu_c", name: "Gamma", actionID: 3 }] };
const session = { jakh_page_orders: { home: ["jakh_core.menu_finance"], "area:jakh_core.menu_area": ["jakh_core.menu_c", "jakh_core.menu_a"] } };
const home = withReorder({ Component: class {}, proxy: (value) => value, signal: { ref: () => () => null }, useProps: () => ({}),
    standardActionServiceProps: {}, registry: { category: () => ({ add() {}, get: () => ({}) }) }, patch() {}, WebClient: class {},
    onMounted() {}, onWillStart() {}, debounce: (fn) => fn, browser: { localStorage: {} }, _t: translate,
    useService: (name) => services[name] || { getAll: () => [area], getMenuAsTree: () => area, getApps: () => apps },
    getModuleEntries: () => apps, getFirstActionMenu: (menu) => menu, iconForMenu: () => "apps", rememberedScreen: () => null,
    getAreaLinks: () => [], getAreaLinkHints: () => new Map(), filterCatalogue: (sections) => sections, normalizeSearch: (text) => text,
    searchMenus: () => [], withAppIcons: (value) => value }, { session });
vm.runInContext(strip(read("../addons/jakh_core/static/src/home.js")) + "\nthis.Home = JakhHome; this.Area = JakhArea; this.Hub = JakhReportHub;", home);

const homePage = new home.Home(); homePage.setup();
eq(homePage.apps.map((entry) => entry.key), ["jakh_core.menu_projects", "jakh_core.menu_finance", "3"],
    "a saved order with one app keeps the others after their standard neighbour; a menu without XML ID is keyed by id");
const keyEvent = (key, rtl = false) => ({ key, preventDefault() { this.prevented = true; },
    currentTarget: { closest: (selector) => (selector.includes("rtl") ? (rtl ? {} : null) : {}) } });
homePage.ordering.reorder.onHandleKey(keyEvent("Home"), "3");
await homePage.ordering.saving;
eq(homePage.apps.map((entry) => entry.key)[0], "3");
eq(calls.at(-1), ["res.users", "set_jakh_page_order", ["home", ["3", "jakh_core.menu_projects", "jakh_core.menu_finance"]]]);
eq(plain(session.jakh_page_orders.home), ["3", "jakh_core.menu_projects", "jakh_core.menu_finance"], "the session copy follows, so the order holds when the page opens again");
assert.equal(homePage.ordering.custom, true);
assert.equal(homePage.ordering.state.announcement, "Untitled is now in place 1 of 3.");
homePage.ordering.reset();
await homePage.ordering.saving;
eq(calls.at(-1)[2], ["home", []], "the standard order is stored as empty");
assert.equal(homePage.ordering.custom, false);
assert.equal(homePage.ordering.state.announcement, "The boxes are back in their standard order.");

const areaPage = new home.Area(); areaPage.props = { action: { params: { menu_xmlid: "jakh_core.menu_area" } } }; areaPage.setup();
assert.equal(areaPage.orderPage, "area:jakh_core.menu_area");
eq(areaPage.sections.map((entry) => entry.section.name), ["Gamma", "Alpha", "Beta"]);
areaPage.ordering.reorder.onHandleKey(keyEvent("ArrowLeft", true), "jakh_core.menu_c");   // Arabic: left moves later
await areaPage.ordering.saving;
eq(areaPage.sections.map((entry) => entry.section.name), ["Alpha", "Gamma", "Beta"]);
eq(calls.at(-1)[2], ["area:jakh_core.menu_area", ["jakh_core.menu_a", "jakh_core.menu_c", "jakh_core.menu_b"]]);
failSaves = true;
areaPage.ordering.reorder.onHandleKey(keyEvent("End"), "jakh_core.menu_a");
await areaPage.ordering.saving;
assert.equal(warnings.length, 1, "a failed save warns instead of pretending the order is kept");
failSaves = false;

const hub = new home.Hub(); hub.props = { action: { params: { menu_xmlid: "jakh_core.menu_area" } } }; hub.setup();
hub.state.sections = [{ key: "finance", label: "Finance", entries: [] }, { key: "plant", label: "Plant", entries: [] },
    { key: "hr", label: "People", entries: [] }];
assert.equal(hub.orderPage, "report_hub");
hub.ordering.reorder.onHandleKey(keyEvent("ArrowDown"), "finance");
await hub.ordering.saving;
eq(hub.shown.map((section) => section.key), ["plant", "finance", "hr"]);
eq(calls.at(-1)[2], ["report_hub", ["plant", "finance", "hr"]]);
hub.chooseSection("hr");
eq(hub.visibleKeys, ["hr"], "with one topic chosen only that topic can move");
const before = calls.length;
hub.ordering.reorder.onHandleKey(keyEvent("ArrowUp"), "hr");
assert.equal(calls.length, before, "nothing moves past a hidden topic");

// ------------------------------------------------------------------ role centre (dashboard.js)
const roleCalls = [];
const dash = withReorder({ Component: class {}, proxy: (value) => value, useProps: () => ({}), standardActionServiceProps: {},
    onMounted() {}, useService: (name) => ({ orm: { call: async (...args) => { roleCalls.push(plain(args)); return true; } } })[name],
    getModuleEntries: () => [], getFirstActionMenu: () => null, registry: { category: () => ({ add() {} }) },
    user: { context: { lang: "en_US" } }, _t: translate, makeContext: (values) => Object.assign({}, ...values), rpc: async () => ({}),
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: {}, Intl });
vm.runInContext(strip(read("../addons/jakh_core/static/src/dashboard.js")) + "\nthis.Dashboard = JakhDashboard;", dash);
const role = new dash.Dashboard(); role.setup();
role.state.data.role_centre = { family: "finance_exec", layout: { order: [], hidden: ["gauges"] } };
eq(role.visibleSections(role.state.data.role_centre), ["kpis", "chart", "reminders", "reports"]);
role.reorder.onHandleKey(keyEvent("ArrowDown"), "kpis");
await role.savingOrder;
eq(role.sectionOrder(role.state.data.role_centre), ["gauges", "chart", "kpis", "reminders", "reports"],
    "one place down among the visible sections steps over the hidden one");
eq(roleCalls.at(-1), ["jakh.dashboard", "set_role_centre_layout",
    ["finance_exec", { order: ["gauges", "chart", "kpis", "reminders", "reports"], hidden: ["gauges"] }]], "hidden sections stay hidden");
assert.equal(role.state.announcement, "Key figures is now in place 2 of 4.");

console.log("Dashboard box dragging: shared helper (pointer, Escape, keyboard, right to left), home apps, area cards, report hub topics and role-centre sections with saving, reset and failed saves passed");
