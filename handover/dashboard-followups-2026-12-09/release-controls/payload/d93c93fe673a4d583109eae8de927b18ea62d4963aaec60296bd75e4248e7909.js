/** @odoo-module **/
import { onPatched, onWillUnmount, proxy } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { _t } from "@web/core/l10n/translation";

/**
 * Drag-and-drop ordering of the boxes on a dashboard (owner request, 9 December 2026: "apply the box dragging across
 * all dashboards"). One behaviour everywhere: a grip on each box (class jakh-reorder-handle) that the pointer drags
 * (mouse, pen, touch) and the arrow keys move (mirrored right to left), Home and End, Escape cancels a drag, the page
 * scrolls near its edges, and each move is announced to screen readers. Boxes carry data-reorder-key; their group is
 * the nearest element matching the root selector. Each user's order is saved on the user, never on shared records.
 */

/** A saved order with unknown or repeated keys dropped and keys added later placed after their standard neighbour. */
export function orderKeys(saved, defaults) {
    const known = new Set(defaults);
    const order = [];
    for (const key of Array.isArray(saved) ? saved : []) {
        if (known.has(key) && !order.includes(key)) order.push(key);
    }
    defaults.forEach((key, index) => {
        if (!order.includes(key)) order.splice(index ? order.indexOf(defaults[index - 1]) + 1 : 0, 0, key);
    });
    return order;
}

/** The order with one key moved to a new index (clamped to the list). */
export function moveKey(order, key, index) {
    if (!order.includes(key)) return order;
    const next = order.filter((item) => item !== key);
    next.splice(Math.max(0, Math.min(index, next.length)), 0, key);
    return next;
}

export function sameOrder(left, right) {
    return left.length === right.length && left.every((key, index) => key === right[index]);
}

/**
 * The pointer and keyboard mechanics for one group of boxes. Options:
 *   root      selector of the element around the boxes (the drag stays inside it; it scrolls near its edges)
 *   order()   the full current order          visible()  the keys shown now, in order (defaults to order())
 *   preview(order)  show an order while dragging (not saved)
 *   commit(order)   keep an order (keyboard move, drop): save it
 *   title(key)      the box's name             moved(title, position, total)  the announcement
 *   announce(text)  where announcements go     dragging(key or null)  the box being dragged, for styling
 */
export class Reorder {
    constructor(options) {
        this.options = { visible: () => options.order(), ...options };
        this.drag = null;
    }

    announceMove(key) {
        const visible = this.options.visible();
        const moved = this.options.moved || ((title, position, total) => _t("%s is now in place %s of %s.", title, position, total));
        this.options.announce(moved(this.options.title(key), visible.indexOf(key) + 1, visible.length));
    }

    /** Arrow keys on a grip move its box one place; Home and End move it to the start or end. */
    onHandleKey(ev, key) {
        const visible = this.options.visible();
        const at = visible.indexOf(key);
        // In Arabic the page runs right to left, so the left arrow moves a box later.
        const rtl = Boolean(ev.currentTarget.closest("[dir='rtl'], .o_rtl"));
        const step = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: rtl ? 1 : -1, ArrowRight: rtl ? -1 : 1 }[ev.key];
        const index = ev.key === "Home" ? 0 : ev.key === "End" ? visible.length - 1 : step === undefined ? null : at + step;
        if (index === null || at < 0) return;
        ev.preventDefault();
        if (index < 0 || index >= visible.length || index === at) return;
        const order = this.options.order();
        this.options.commit(moveKey(order, key, order.indexOf(visible[index])));
        this.focusKey = key;
        this.focusRoot = ev.currentTarget.closest(this.options.root);
        this.announceMove(key);
    }

    /** After a keyboard move the box is drawn again: keep the focus on its grip. */
    restoreFocus() {
        if (!this.focusKey || !this.focusRoot) return;
        const handle = [...this.focusRoot.querySelectorAll("[data-reorder-key]")]
            .find((box) => box.dataset.reorderKey === this.focusKey)?.querySelector(".jakh-reorder-handle");
        this.focusKey = null;
        if (handle && document.activeElement !== handle) handle.focus();
    }

    /** Pointer drag: the box follows the pointer over the others and drops on release. */
    startDrag(ev, key) {
        if (ev.button !== undefined && ev.button !== 0) return;
        ev.preventDefault();
        this.stopDrag();
        const root = ev.currentTarget.closest(this.options.root);
        // Listeners sit on the document: the dragged box's element moves while it is dragged.
        const drag = { key, root, pointerId: ev.pointerId, y: ev.clientY, before: this.options.order(), frame: null, over: null };
        drag.move = (moveEvent) => this.dragOver(moveEvent);
        drag.end = (endEvent) => { if (endEvent.pointerId === drag.pointerId) this.stopDrag(endEvent.type === "pointercancel"); };
        drag.escape = (keyEvent) => { if (keyEvent.key === "Escape") { keyEvent.preventDefault(); this.stopDrag(true); } };
        document.addEventListener("pointermove", drag.move);
        document.addEventListener("pointerup", drag.end);
        document.addEventListener("pointercancel", drag.end);
        document.addEventListener("keydown", drag.escape, true);
        drag.frame = requestAnimationFrame(() => this.autoScroll());
        this.drag = drag;
        this.options.dragging?.(key);
    }

    dragOver(ev) {
        const drag = this.drag;
        if (!drag || ev.pointerId !== drag.pointerId) return;
        drag.y = ev.clientY;
        const target = document.elementFromPoint(ev.clientX, ev.clientY)?.closest("[data-reorder-key]");
        const over = target && target.closest(this.options.root) === drag.root ? target.dataset.reorderKey : null;
        if (!over || over === drag.key) { drag.over = null; return; }
        // Move once per box entered: the box under the pointer shifts after the move and must not swing back.
        if (over === drag.over) return;
        drag.over = over;
        const order = this.options.order();
        this.options.preview(moveKey(order, drag.key, order.indexOf(over)));
    }

    /** Near the top or bottom of the page it scrolls, so a box can travel the whole page. */
    autoScroll() {
        const drag = this.drag;
        if (!drag) return;
        const scroller = drag.root.closest(".o_action, .o_content") || drag.root;
        const box = scroller.getBoundingClientRect();
        const top = Math.max(box.top, 0), bottom = Math.min(box.bottom, window.innerHeight);
        const edge = 70;
        const step = drag.y < top + edge ? -Math.ceil((top + edge - drag.y) / 4)
            : drag.y > bottom - edge ? Math.ceil((drag.y - bottom + edge) / 4) : 0;
        if (step) scroller.scrollTop += Math.max(-24, Math.min(24, step));
        drag.frame = requestAnimationFrame(() => this.autoScroll());
    }

    stopDrag(cancel = false) {
        const drag = this.drag;
        if (!drag) return;
        this.drag = null;
        cancelAnimationFrame(drag.frame);
        document.removeEventListener("pointermove", drag.move);
        document.removeEventListener("pointerup", drag.end);
        document.removeEventListener("pointercancel", drag.end);
        document.removeEventListener("keydown", drag.escape, true);
        this.options.dragging?.(null);
        if (cancel) { this.options.preview(drag.before); return; }
        if (!sameOrder(this.options.order(), drag.before)) {
            this.options.commit(this.options.order());
            this.announceMove(drag.key);
        }
    }
}

/** A Reorder bound to a component: focus is kept after keyboard moves and a drag ends with the component. */
export function useReorder(options) {
    const reorder = new Reorder(options);
    onPatched(() => reorder.restoreFocus());
    onWillUnmount(() => reorder.stopDrag());
    return reorder;
}

/** Hint on every grip. */
export function reorderHint() { return _t("Drag to move. The arrow keys move it too."); }

/** The orders of the pages that keep theirs in res.users.jakh_page_orders, loaded with the session. */
export function savedPageOrder(page) {
    const orders = session.jakh_page_orders;
    return Array.isArray(orders?.[page]) ? orders[page] : [];
}

/** The browser event fired after a person saves a page's order, so other parts of the screen (the side menu) follow. */
export const PAGE_ORDER_EVENT = "jakh-page-order";

/** Items in the person's saved order for a page (items it does not name keep their standard place). */
export function sortByPageOrder(page, items, keyOf) {
    const order = orderKeys(savedPageOrder(page), items.map(keyOf));
    return [...items].sort((left, right) => order.indexOf(keyOf(left)) - order.indexOf(keyOf(right)));
}

/**
 * Ordering for a page whose boxes are known in the browser (home apps, area cards, report hub topics): saved per user
 * and page in res.users.jakh_page_orders. page() and keys() are read each time (the keys a person sees can change).
 * Returns { state, order(), sort(items, keyOf), custom, reset(), reorder, handleLabel(title) }.
 */
export function usePageOrder({ page, keys, title, root, moved, visible }) {
    const orm = useService("orm");
    const notification = useService("notification");
    const state = proxy({ saved: savedPageOrder(page()), live: null, dragging: null, announcement: "" });
    let saving = Promise.resolve();
    const ordering = {
        state,
        order() { return state.live || orderKeys(state.saved, keys()); },
        sort(items, keyOf) {
            const order = ordering.order();
            return [...items].sort((left, right) => order.indexOf(keyOf(left)) - order.indexOf(keyOf(right)));
        },
        get custom() { return !sameOrder(ordering.order(), keys()); },
        save(order) {
            const stored = sameOrder(order, keys()) ? [] : [...order];
            state.saved = stored;
            state.live = null;
            if (session.jakh_page_orders) session.jakh_page_orders[page()] = stored;
            globalThis.dispatchEvent?.(new CustomEvent(PAGE_ORDER_EVENT, { detail: { page: page() } }));
            saving = saving.then(async () => {
                try {
                    await orm.call("res.users", "set_jakh_page_order", [page(), stored]);
                } catch {
                    notification?.add(_t("Your layout could not be saved. It will reset when you reload the page."), { type: "warning" });
                }
            });
            return saving;
        },
        get saving() { return saving; },
        reset() {
            ordering.save(keys());
            state.announcement = _t("The boxes are back in their standard order.");
        },
        handleLabel(name) { return _t("Move: %s", name); },
        hint: reorderHint(),
    };
    ordering.reorder = useReorder({
        root, order: () => ordering.order(), visible: visible || (() => ordering.order()), title, moved,
        preview: (order) => { state.live = order; },
        commit: (order) => ordering.save(order),
        announce: (text) => { state.announcement = text; },
        dragging: (key) => { state.dragging = key; },
    });
    return ordering;
}
