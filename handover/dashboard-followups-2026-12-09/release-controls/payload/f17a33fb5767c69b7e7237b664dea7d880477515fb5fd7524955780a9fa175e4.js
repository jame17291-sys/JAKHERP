/** @odoo-module **/

import { Component, onMounted, onPatched, onWillDestroy, proxy, signal, useEffect, useListener } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { router, routerBus } from "@web/core/browser/router";
import { useBus, useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { WebClient } from "@web/webclient/webclient";
import { _t } from "@web/core/l10n/translation";
import { accordionExpanded, chooseActionMenu, getSectionEntries, hasUniqueBranchAction, iconForMenu, rememberLastScreen } from "@jakh_core/navigation";
import { employeeShortcuts } from "@jakh_branding/interior_navigation";
import { PAGE_ORDER_EVENT, sortByPageOrder } from "@jakh_core/reorder";

/** A menu's key in a saved page order (as on the home screen and area pages): its XML ID, else its id. */
const orderKey = (menu) => menu.xmlid || String(menu.id);
const COLLAPSED_STORAGE_KEY = "jakh.sidebar.collapsed.v1";

/** A native-menu presentation: no additional actions, routing or access grants. */
export class JakhSidebar extends Component {
    static template = "jakh_branding.Sidebar";
    root = signal.ref();
    mobileToggle = signal.ref();

    setup() {
        this.menuService = useService("menu");
        this.actionService = useService("action");
        this.mediaQuery = window.matchMedia("(max-width: 767px)");
        let collapsed = false;
        try {
            collapsed = browser.localStorage.getItem(COLLAPSED_STORAGE_KEY) === "true";
        } catch {
            // Private browsing/storage restrictions must not prevent navigation.
        }
        this.state = proxy({
            activeMenuId: null,
            expanded: {},
            collapsed,
            mobileOpen: false,
            isMobile: this.mediaQuery.matches,
            navigating: false,
            revision: 0,
        });
        const followOrder = () => { this.state.revision += 1; };
        browser.addEventListener(PAGE_ORDER_EVENT, followOrder);
        onWillDestroy(() => browser.removeEventListener(PAGE_ORDER_EVENT, followOrder));
        this.focusDrawerOnPatch = false;
        this.navigationRendered = false;
        this.syncSelection();
        useBus(this.env.bus, "MENUS:APP-CHANGED", () => this.syncSelection());
        useBus(this.env.bus, "ACTION_MANAGER:UI-UPDATED", () => {
            if (this.state.navigating) {
                this.navigationRendered = true;
                if (this.state.isMobile) {
                    this.closeMobile(false);
                }
            }
            this.syncSelection();
        });
        useBus(routerBus, "ROUTE_CHANGE", () => this.syncSelection());
        useListener(this.mediaQuery, "change", () => {
            this.state.isMobile = this.mediaQuery.matches;
            if (!this.state.isMobile) {
                this.state.mobileOpen = false;
            }
        });
        useListener(window, "keydown", (event) => this.onWindowKeydown(event));
        useEffect(() => {
            document.body.classList.add("jakh-sidebar-enabled");
            document.body.classList.toggle("jakh-sidebar-collapsed", this.state.collapsed);
            document.body.classList.toggle("jakh-sidebar-mobile-open", this.state.isMobile && this.state.mobileOpen);
        });
        onMounted(() => this.syncSelection());
        onPatched(() => {
            if (this.focusDrawerOnPatch && this.state.mobileOpen) {
                this.focusDrawerOnPatch = false;
                this.root()?.querySelector("button, a[href]")?.focus();
            }
        });
        onWillDestroy(() => {
            document.body.classList.remove("jakh-sidebar-enabled", "jakh-sidebar-collapsed", "jakh-sidebar-mobile-open");
        });
    }

    /** The home screen lists every app; elsewhere the sidebar shows the current app's sections. */
    get onHome() {
        this.state.revision;
        return this.actionService.currentController?.action?.tag === "jakh_home";
    }

    get currentApp() {
        this.state.revision;
        return this.onHome ? null : this.menuService.getCurrentApp();
    }

    get entries() {
        this.state.revision;
        // 9 December 2026: the apps, and an area's pages, follow the order the person gave the home screen or that
        // area's overview.
        const page = this.currentApp ? `area:${this.currentApp.xmlid}` : "home";
        const entries = sortByPageOrder(page, getSectionEntries(this.menuService, this.currentApp?.id), orderKey);
        return this.currentApp?.xmlid === "jakh_core.menu_area_people" ? employeeShortcuts(entries) : entries;
    }

    get sectionLabel() {
        return this.currentApp?.name || _t("Apps");
    }

    goHome() {
        if (this.state.isMobile) {
            this.closeMobile(false);
        }
        return this.actionService.doAction("jakh_core.action_home", { clearBreadcrumbs: true });
    }

    get toggleLabel() {
        if (this.state.isMobile) return _t("Close navigation");
        return this.state.collapsed ? _t("Expand navigation") : _t("Collapse navigation");
    }

    findPath(menuId, entries = this.entries, ancestors = []) {
        for (const menu of entries) {
            const path = [...ancestors, menu.id];
            if (menu.id === menuId) {
                return path;
            }
            const found = this.findPath(menuId, menu.childrenTree || [], path);
            if (found.length) {
                return found;
            }
        }
        return [];
    }

    syncSelection() {
        this.state.revision += 1;
        const action = this.actionService.currentController?.action;
        const firstRouteAction = router.current.actionStack?.[0]?.action;
        const matches = this.menuService.getAll().filter((menu) =>
            (action?.id && String(menu.actionID) === String(action.id)) ||
            (!action?.id && firstRouteAction && (menu.actionID === firstRouteAction || menu.actionPath === firstRouteAction))
        );
        // An app root can share its action with a visible child (notably the
        // Construction root and Dashboard). Highlight the rendered entry,
        // never an invisible app root. Retain the selected leaf when a native
        // action legitimately appears under more than one menu.
        const visibleMatches = matches.filter((menu) => this.findPath(menu.id).length > 0);
        if (!visibleMatches.length && matches.length && !this.onHome && this.menuService.setCurrentMenu) {
            // R45: a screen reached by link, search, breadcrumb or browser Back shows its own area, not the one
            // the person was in before (the owner found Invoices listed under Productivity).
            const visibleApps = new Set(this.menuService.getApps().map((app) => app.id));
            const target = chooseActionMenu(matches, visibleApps,
                (menu) => !this.menuService.getMenuAsTree(menu.id).childrenTree?.length);
            if (target && target.appID !== this.menuService.getCurrentApp()?.id) {
                this.menuService.setCurrentMenu(target); // MENUS:APP-CHANGED syncs the sidebar again
                return;
            }
        }
        const active = visibleMatches.find((menu) => menu.xmlid === "jakh_core.menu_dashboard") ||
            visibleMatches.find((menu) => menu.id === this.state.activeMenuId) ||
            visibleMatches.find((menu) => !this.menuService.getMenuAsTree(menu.id).childrenTree.length) ||
            visibleMatches[0];
        if (!active) {
            this.state.activeMenuId = null;
            return;
        }
        if (!this.onHome && !this.currentApp && active.appID && this.menuService.setCurrentMenu) {
            // A page loaded straight from its address: show its area (MENUS:APP-CHANGED syncs again).
            this.menuService.setCurrentMenu(active);
            return;
        }
        if (this.state.activeMenuId !== active.id) {
            this.state.activeMenuId = active.id;
            // R45 accordion: arriving on a screen opens its group only; groups opened elsewhere close.
            this.state.expanded = accordionExpanded([], this.findPath(active.id));
        }
        // Each area remembers its last screen (written only when it changes).
        rememberLastScreen(browser.localStorage, this.currentApp?.xmlid, active.xmlid);
    }

    isActive(menu) {
        return this.state.activeMenuId === menu.id;
    }

    isAncestor(menu) {
        return !this.isActive(menu) && this.findPath(this.state.activeMenuId, [menu]).length > 0;
    }

    isExpanded(menu) {
        return Boolean(this.state.expanded[menu.id]);
    }

    hasUniqueBranchAction(menu) {
        return hasUniqueBranchAction(menu, this.entries);
    }

    iconFor(menu) {
        return iconForMenu(menu);
    }

    toggleBranch(menu) {
        if (this.state.collapsed && !this.state.isMobile) {
            this.setCollapsed(false);
        }
        if (this.state.expanded[menu.id]) {
            this.state.expanded[menu.id] = false;
        } else {
            // Accordion: the group opened, its parents and the current screen's group stay open; the rest close.
            this.state.expanded = accordionExpanded(this.findPath(menu.id), this.findPath(this.state.activeMenuId));
        }
    }

    /** The area's own page (its overview of sections), from the area name at the top of the sidebar. */
    get onAreaPage() {
        this.state.revision;
        const action = this.actionService.currentController?.action;
        return action?.tag === "jakh_area" && action?.params?.menu_xmlid === this.currentApp?.xmlid;
    }

    async openArea() {
        const area = this.currentApp;
        if (!area?.actionID || this.state.navigating) {
            return;
        }
        await this.selectMenu(area);
    }

    /** Keyboard: Up/Down move between entries, Home/End jump, Right opens a group and Left closes it (mirrored in
     * Arabic); Enter and Space press the entry as any button. */
    onNavKeydown(event) {
        const keys = ["ArrowDown", "ArrowUp", "Home", "End", "ArrowLeft", "ArrowRight"];
        if (!keys.includes(event.key) || event.altKey || event.ctrlKey || event.metaKey) {
            return;
        }
        const items = [...this.root().querySelectorAll(".jakh_sidebar_navigation button:not([disabled])")]
            .filter((element) => element.getClientRects().length);
        const index = items.indexOf(document.activeElement);
        if (index < 0) {
            return;
        }
        const current = items[index];
        const rtl = document.documentElement.dir === "rtl" || document.body.classList.contains("o_rtl");
        const open = event.key === (rtl ? "ArrowLeft" : "ArrowRight");
        const close = event.key === (rtl ? "ArrowRight" : "ArrowLeft");
        let next = null;
        if (event.key === "ArrowDown") next = items[index + 1];
        else if (event.key === "ArrowUp") next = items[index - 1];
        else if (event.key === "Home") next = items[0];
        else if (event.key === "End") next = items.at(-1);
        else if (open || close) {
            const expanded = current.getAttribute("aria-expanded");
            const id = Number(current.closest("li")?.dataset.menuId);
            if (open && expanded === "false" && id) {
                this.toggleBranch({ id });
            } else if (close && expanded === "true" && id) {
                this.state.expanded[id] = false;
            } else if (close) {
                next = current.closest(".jakh_sidebar_children")?.closest("li")?.querySelector(":scope > button");
            }
        }
        event.preventDefault();
        next?.focus();
    }

    async selectMenu(menu) {
        if (!menu.actionID || this.state.navigating) {
            return;
        }
        const previousController = this.actionService.currentController;
        this.navigationRendered = false;
        this.state.navigating = true;
        try {
            // Native selectMenu invokes the native action service, including
            // CLEAR-UNCOMMITTED-CHANGES. Never substitute a direct URL/router.
            await this.menuService.selectMenu(menu);
            const controller = this.actionService.currentController;
            if (controller !== previousController || this.navigationRendered) {
                this.state.activeMenuId = menu.id;
                this.syncSelection();
                if (this.state.isMobile) {
                    this.closeMobile(false);
                }
            }
        } finally {
            this.state.navigating = false;
        }
    }

    setCollapsed(collapsed) {
        this.state.collapsed = collapsed;
        try {
            browser.localStorage.setItem(COLLAPSED_STORAGE_KEY, String(collapsed));
        } catch {
            // The current session still has a working collapse control.
        }
    }

    toggleSidebar() {
        if (this.state.isMobile) {
            this.closeMobile();
        } else {
            this.setCollapsed(!this.state.collapsed);
        }
    }

    openMobile() {
        this.state.mobileOpen = true;
        this.focusDrawerOnPatch = true;
    }

    closeMobile(restoreFocus = true) {
        this.state.mobileOpen = false;
        this.focusDrawerOnPatch = false;
        if (restoreFocus) {
            this.mobileToggle()?.focus();
        }
    }

    onWindowKeydown(event) {
        if (this.state.isMobile && this.state.mobileOpen && event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            this.closeMobile();
        }
    }

    onDrawerKeydown(event) {
        if (!this.state.isMobile || !this.state.mobileOpen || event.key !== "Tab") {
            return;
        }
        const focusable = [...this.root().querySelectorAll("button:not([disabled]), a[href]")]
            .filter((element) => element.getClientRects().length);
        const first = focusable[0];
        const last = focusable.at(-1);
        if (!first) return;
        if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
        }
    }
}

patch(WebClient, {
    components: { ...WebClient.components, JakhSidebar },
});
