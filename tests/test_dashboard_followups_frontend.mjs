/** 9 December 2026 follow-ups to dashboard dragging: the side menu follows a person's saved home and area orders, a
 * saved order is announced to the rest of the screen, and a system administrator can view any role centre. */
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import { withReorder } from "./reorder_context.mjs";

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), "utf8");
const strip = (source) => source.replace(/^import .*;$/gm, "").replace(/^export /gm, "");
const plain = (value) => JSON.parse(JSON.stringify(value));
const eq = (actual, expected, message) => assert.deepEqual(plain(actual), expected, message);

// ------------------------------------------------------------------ sortByPageOrder
const session = { jakh_page_orders: { home: ["c.app", "a.app", "b.app", "4"], "area:a.app": ["a.two", "a.one"] } };
const base = withReorder({}, { session });
const key = (menu) => menu.xmlid || String(menu.id);
const apps = [{ id: 1, xmlid: "a.app" }, { id: 2, xmlid: "b.app" }, { id: 3, xmlid: "c.app" }, { id: 4, xmlid: "" }];
eq(base.sortByPageOrder("home", apps, key).map(key), ["c.app", "a.app", "b.app", "4"], "the saved order");
eq(base.sortByPageOrder("home", [...apps, { id: 5, xmlid: "new.app" }], key).map(key), ["c.app", "a.app", "b.app", "4", "new.app"], "a new app after its standard neighbour");
eq(base.sortByPageOrder("report_hub", apps, key).map(key), ["a.app", "b.app", "c.app", "4"], "no saved order: standard order");

// ------------------------------------------------------------------ saving announces the order to the screen
const events = [];
const announcing = withReorder({ dispatchEvent: (event) => events.push(event), useService: (name) => name === "orm"
    ? { call: async () => true } : { add() {} } }, { session: { jakh_page_orders: {} } });
const ordering = announcing.usePageOrder({ page: () => "home", keys: () => ["x", "y"], title: (k) => k, root: ".grid" });
await ordering.save(["y", "x"]);
assert.equal(events.length, 1);
assert.equal(events[0].type, announcing.PAGE_ORDER_EVENT);
eq(events[0].detail, { page: "home" });

// ------------------------------------------------------------------ the side menu follows the saved orders
let listener = null;
const tree = { home: apps, 1: [{ id: 11, xmlid: "a.one" }, { id: 12, xmlid: "a.two" }] };
const sidebarContext = withReorder({
    Component: class {}, onMounted() {}, onPatched() {}, onWillDestroy() {}, signal: { ref: () => () => null }, useEffect() {},
    useListener() {}, router: { current: {} }, routerBus: {}, useBus() {}, patch() {}, WebClient: { components: {} },
    browser: { localStorage: { getItem: () => null }, addEventListener: (type, fn) => { listener = { type, fn }; }, removeEventListener() {} },
    employeeShortcuts: (entries) => entries, getSectionEntries: (service, appId) => tree[appId ?? "home"],
    hasUniqueBranchAction: () => false, iconForMenu: () => "x", accordionExpanded: () => false, chooseActionMenu: () => null,
    rememberLastScreen() {}, window: { matchMedia: () => ({ matches: false, addEventListener() {} }) },
    useService: () => ({ getCurrentApp: () => null }),
}, { session });
vm.runInContext(strip(read("../addons/jakh_branding/static/src/sidebar.js")) + "\nthis.Sidebar = JakhSidebar;", sidebarContext);
const sidebar = Object.create(sidebarContext.Sidebar.prototype);
sidebar.state = { revision: 0 };
Object.defineProperty(sidebar, "currentApp", { value: null, writable: true }); // its getter reads the menu service
eq(sidebar.entries.map(key), ["c.app", "a.app", "b.app", "4"], "the apps follow the home screen order");
sidebar.currentApp = { id: 1, xmlid: "a.app" };
eq(sidebar.entries.map(key), ["a.two", "a.one"], "an area's pages follow its overview order");

// The listener is registered in setup and bumps the revision the entries depend on.
const live = Object.create(sidebarContext.Sidebar.prototype);
try { live.setup(); } catch { /* the rest of setup needs the full web client */ }
assert.equal(listener?.type, "jakh-page-order", "the side menu listens for saved orders");

// ------------------------------------------------------------------ administrator role view (dashboard.js)
const calls = [];
const dash = withReorder({ Component: class {}, proxy: (value) => value, useProps: () => ({}), standardActionServiceProps: {},
    onMounted() {}, useService: (name) => ({ orm: { call: async (...args) => { calls.push(plain(args));
        return args[1] === "get_data" ? { cards: [], companies: [], portfolio: [], role_choices: [{ family: "leadership" }, { family: "plant" }],
            role_centre: { family: "leadership", period: { key: "month" } } } : { family: args[3]?.role_family || "leadership" }; } } })[name],
    getModuleEntries: () => [], getFirstActionMenu: () => null, registry: { category: () => ({ add() {} }) },
    user: { context: { lang: "en_US" } }, makeContext: (values) => Object.assign({}, ...values), rpc: async () => ({}),
    JakhProblemNumber: class {}, JakhChart: class {}, JAKH_COLORS: {}, Intl });
vm.runInContext(strip(read("../addons/jakh_core/static/src/dashboard.js")) + "\nthis.Dashboard = JakhDashboard;", dash);
const view = new dash.Dashboard(); view.setup();
await view.refresh();
eq(calls.at(-1)[3].role_family, false, "nothing chosen yet: the server picks");
assert.equal(view.shownRole, "leadership");
await view.setRole("plant");
eq(calls.at(-1), ["jakh.dashboard", "get_role_centre", [], { period: "month", role_family: "plant" }], "only the role centre reloads");
assert.equal(view.state.data.role_centre.family, "plant");
assert.equal(dash.browser.localStorage.getItem("jakh.dashboard.roleView.v1"), "plant", "kept in this browser");
await view.refresh();
assert.equal(calls.at(-1)[3].role_family, "plant", "a refresh keeps the chosen role");
const again = new dash.Dashboard(); again.setup();
assert.equal(again.state.roleFamily, "plant", "a new visit opens on the chosen role");
await view.setRole("");
assert.equal(dash.browser.localStorage.getItem("jakh.dashboard.roleView.v1"), null);

console.log("Dashboard follow-ups: side menu order, order announcement and administrator role view passed");
