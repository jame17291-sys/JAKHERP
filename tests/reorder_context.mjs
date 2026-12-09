/** Loads the shared dashboard drag helper (addons/jakh_core/static/src/reorder.js) into a test's vm context. */
import fs from "node:fs";
import vm from "node:vm";

export const reorderSource = fs.readFileSync(new URL("../addons/jakh_core/static/src/reorder.js", import.meta.url), "utf8");

export function withReorder(context, { session = { jakh_page_orders: {} } } = {}) {
    const stored = new Map();
    const localStorage = { getItem: (key) => stored.get(key) ?? null, setItem: (key, value) => stored.set(key, String(value)),
        removeItem: (key) => stored.delete(key) };
    const defaults = { onPatched() {}, onWillUnmount() {}, proxy: (value) => value, useService() {}, session,
        browser: { localStorage, addEventListener() {}, removeEventListener() {} }, CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init?.detail; } },
        _t: (text, ...args) => args.reduce((value, arg) => value.replace("%s", arg), text) };
    for (const [key, value] of Object.entries(defaults)) {
        if (!(key in context)) context[key] = value;
    }
    if (!vm.isContext(context)) vm.createContext(context);
    vm.runInContext(reorderSource.replace(/^import .*;$/gm, "").replace(/^export /gm, "")
        + "\nObject.assign(globalThis, { orderKeys, moveKey, sameOrder, Reorder, useReorder, reorderHint, savedPageOrder, usePageOrder, sortByPageOrder, PAGE_ORDER_EVENT });", context);
    return context;
}
