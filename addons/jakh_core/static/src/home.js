/** @odoo-module **/

import { Component, onMounted, onWillStart, proxy, signal, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { debounce } from "@web/core/utils/timing";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { WebClient } from "@web/webclient/webclient";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import "@web/webclient/menus/menu_providers";
import { usePageOrder } from "@jakh_core/reorder";
import { filterCatalogue, getAreaLinkHints, getAreaLinks, getFirstActionMenu, getModuleEntries, iconForMenu, normalizeSearch, rememberedScreen, searchMenus, withAppIcons } from "@jakh_core/navigation";

/** A menu's key in a saved box order: its XML ID, which stays the same across databases and upgrades. */
export function menuKey(menu) { return menu.xmlid || String(menu.id); }

export function recordAction(record) {
    return { type: "ir.actions.act_window", res_model: record.model, res_id: record.id, views: [[false, "form"]], target: "current" };
}

/** The JAKH home screen: every app the user can open as a labelled icon, and one search box
 * for menus and documents. */
export class JakhHome extends Component {
    static template = "jakh_core.Home";
    props = useProps(standardActionServiceProps);
    state = proxy({ query: "", records: [], searching: false });
    input = signal.ref();
    token = 0;

    setup() {
        this.menu = useService("menu");
        this.action = useService("action");
        this.orm = useService("orm");
        this.searchRecords = debounce(this.loadRecords.bind(this), 250);
        onMounted(() => this.input()?.focus());
        // 9 December 2026: each person can drag the app tiles into their own order.
        this.ordering = usePageOrder({ page: () => "home", keys: () => this.allApps.map((entry) => menuKey(entry.app)),
            title: (key) => this.allApps.find((entry) => menuKey(entry.app) === key)?.app.name || key,
            root: ".jakh-home-grid" });
    }

    get allApps() {
        // R45: an area opens again on the screen last used in it (said on its tile), else on its own page.
        return getModuleEntries(this.menu).map((app) => ({
            app, key: menuKey(app), icon: iconForMenu(app), destination: app.actionID ? app : getFirstActionMenu(app),
            lastScreen: rememberedScreen(app, browser.localStorage),
        })).filter((entry) => entry.destination);
    }

    get apps() { return this.ordering.sort(this.allApps, (entry) => entry.key); }

    get menuResults() {
        return this.state.query ? searchMenus(this.menu, this.state.query, 8) : [];
    }

    onInput(ev) {
        this.state.query = ev.target.value;
        // Invalidate an outstanding RPC immediately, before the debounce delay.
        ++this.token;
        this.state.records = [];
        this.state.searching = normalizeSearch(this.state.query).replace(/^[a-z]+:/, "").trim().length >= 2;
        this.searchRecords();
    }

    async loadRecords() {
        const query = this.state.query;
        const token = ++this.token;
        if (normalizeSearch(query).replace(/^[a-z]+:/, "").trim().length < 2) {
            this.state.records = [];
            this.state.searching = false;
            return;
        }
        this.state.searching = true;
        try {
            const records = await this.orm.call("jakh.global.search", "jakh_search", [query], { limit: 5 });
            if (token === this.token) this.state.records = records;
        } finally {
            if (token === this.token) this.state.searching = false;
        }
    }

    onKeydown(ev) {
        if (ev.key === "Enter") {
            const menu = this.menuResults[0];
            if (menu) return this.openMenu(menu);
            const record = this.state.records[0];
            if (record) return this.openRecord(record);
        } else if (ev.key === "Escape" && this.state.query) {
            ev.preventDefault();
            ev.target.value = "";
            ++this.token;
            this.state.searching = false;
            this.state.query = "";
            this.state.records = [];
        }
    }

    openApp(entry) { return this.menu.selectMenu(entry.lastScreen || entry.destination); }
    openGuides() { return this.action.doAction("jakh_core.action_guides"); }
    openMenu(item) { return this.menu.selectMenu(item.menu); }
    openRecord(record) { return this.action.doAction(recordAction(record)); }
    iconFor(menu) { return iconForMenu(menu); }
}

/** An area's landing page: its sections as cards, each with the pages inside it. */
export class JakhArea extends Component {
    static template = "jakh_core.Area";
    props = useProps(standardActionServiceProps);

    setup() {
        this.menu = useService("menu");
        this.ordering = usePageOrder({ page: () => this.orderPage, keys: () => this.orderKeys,
            title: (key) => this.orderTitle(key), root: this.orderRoot, visible: () => this.visibleKeys });
        onMounted(() => {
            const area = this.areaMenu;
            if (area && this.menu.getCurrentApp()?.id !== area.id && this.menu.setCurrentMenu) {
                this.menu.setCurrentMenu(area);
            }
        });
    }

    /** What an area shows above its sections: a module registers a component under the area's menu (1 January 2027). */
    get overview() { return registry.category("jakh_area_overviews").get(this.props.action?.params?.menu_xmlid, null); }

    get areaMenu() {
        const xmlid = this.props.action?.params?.menu_xmlid;
        return this.menu.getAll().find((menu) => menu.xmlid === xmlid);
    }

    get area() {
        const menu = this.areaMenu;
        return menu ? this.menu.getMenuAsTree(menu.id) : null;
    }

    /** The area's sections in their standard (menu) order. */
    get areaSections() {
        return (this.area?.childrenTree || []).map((section) => {
            const links = section.childrenTree?.length ? getAreaLinks(section) : [];
            return { section, key: menuKey(section), icon: iconForMenu(section), links, hints: getAreaLinkHints(section, links) };
        }).filter((entry) => entry.section.actionID || entry.links.length);
    }

    /** The sections in the person's own order (9 December 2026: area cards can be dragged). */
    get sections() { return this.ordering.sort(this.areaSections, (entry) => entry.key); }

    // Box order: one saved order per area page; the report hub orders its report topics instead.
    get orderPage() { return `area:${this.props.action?.params?.menu_xmlid || ""}`; }
    get orderKeys() { return this.areaSections.map((entry) => entry.key); }
    get visibleKeys() { return this.ordering.order(); }
    get orderRoot() { return ".jakh-area-grid"; }
    orderTitle(key) { return this.areaSections.find((entry) => entry.key === key)?.section.name || key; }

    open(menu) { return this.menu.selectMenu(menu); }
    iconFor(menu) { return iconForMenu(menu); }
}

// How a catalogue entry shows and what it gives to take away (jakh.report.catalogue codes).
const CATALOGUE_LABELS = {
    list: _t("List"), pivot: _t("Pivot"), graph: _t("Graph"), form: _t("Form"), calendar: _t("Calendar"),
    kanban: _t("Kanban"), dashboard: _t("Dashboard"), spreadsheet: _t("Spreadsheet"), board: _t("My Dashboard"),
    xlsx: "XLSX", pdf: "PDF", csv: "CSV",
};

/** The Reports hub (R2, 31 October 2026): every report the person may open, from the report
 * catalogue, by subject, with what it answers, who uses it and where it lives. Opening an entry
 * opens its own menu or action; the hub never copies a report. */
export class JakhReportHub extends JakhArea {
    static template = "jakh_core.ReportHub";
    state = proxy({ query: "", sections: [], loading: true, error: "", section: "all" });

    setup() {
        super.setup();
        this.orm = useService("orm");
        this.action = useService("action");
        onWillStart(() => this.load());
    }

    async load() {
        try {
            this.state.sections = await this.orm.call("jakh.report.catalogue", "get_catalogue", []);
        } catch (error) {
            this.state.error = error.message || _t("The report list could not be loaded.");
        } finally {
            this.state.loading = false;
        }
    }

    get shown() {
        return this.ordering.sort(filterCatalogue(this.state.sections, this.state.query)
            .filter(section => this.state.section === "all" || section.key === this.state.section), (section) => section.key);
    }

    get orderPage() { return "report_hub"; }
    get orderKeys() { return this.state.sections.map((section) => section.key); }
    get visibleKeys() { return this.shown.map((section) => section.key); }
    get orderRoot() { return ".jakh-hub-sections"; }
    orderTitle(key) { return this.state.sections.find((section) => section.key === key)?.label || key; }

    get count() {
        return this.state.sections.reduce((total, section) => total + section.entries.length, 0);
    }

    /** Pages in the Reports menu the catalogue does not list yet, so the hub never hides a way in. */
    get others() {
        if (this.state.section !== "all") return [];
        const entries = this.state.sections.flatMap((section) => section.entries);
        const menus = new Set(entries.map((entry) => entry.menu_id));
        const actions = new Set(entries.map((entry) => entry.opens));
        const words = normalizeSearch(this.state.query).split(" ").filter(Boolean);
        return this.sections.flatMap((entry) => entry.links.length ? entry.links : [entry.section])
            .filter((menu) => menu.actionID && !menus.has(menu.id) && !actions.has(menu.actionID))
            .filter((menu) => words.every((word) => normalizeSearch(menu.name).includes(word)));
    }

    label(code) { return CATALOGUE_LABELS[code] || code; }
    onInput(ev) { this.state.query = ev.target.value; }
    chooseSection(key) { this.state.section = key; }

    openEntry(entry) {
        if (entry.action_id) return this.action.doAction(entry.action_id);
        return this.menu.selectMenu(entry.menu_id);
    }
}

registry.category("actions").add("jakh_home", JakhHome);
registry.category("actions").add("jakh_area", JakhArea);
registry.category("actions").add("jakh_report_hub", JakhReportHub);

// Documents in the menu search (Ctrl+K, then "/"): numbers and names across the ERP.
registry.category("command_categories").add("jakh_records", { namespace: "/", name: _t("Documents") }, { sequence: 30 });
registry.category("command_setup").add("/", {
    emptyMessage: _t("No menu or document found"),
    name: _t("menus and documents"),
    placeholder: _t("Search menus and documents (e.g. po: 00012)..."),
}, { force: true });
// Its app rows show the same icons as the home screen.
patch(registry.category("command_provider").get("menu"), {
    provide() {
        const menuService = useService("menu");
        return withAppIcons(super.provide(...arguments), getModuleEntries(menuService));
    },
});
registry.category("command_provider").add("jakh_records", {
    namespace: "/",
    async provide(options) {
        const orm = useService("orm");
        const action = useService("action");
        const query = options.searchValue || "";
        if (normalizeSearch(query).replace(/^[a-z]+:/, "").trim().length < 2) return [];
        const records = await orm.call("jakh.global.search", "jakh_search", [query], { limit: 5 });
        return records.map((record) => ({
            category: "jakh_records",
            name: `${record.name} · ${record.type}`,
            action: () => action.doAction(recordAction(record)),
        }));
    },
});

/** A visible search button in the top bar: the same menu and document search as Ctrl+K. */
export class JakhSearchButton extends Component {
    static template = "jakh_core.SearchButton";
    setup() {
        this.command = useService("command");
        this.shortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘K" : "Ctrl+K";
    }
    open() { this.command.openMainPalette({ searchValue: "/" }); }
}
registry.category("systray").add("jakh_core.search", { Component: JakhSearchButton }, { sequence: 1000 });

// Without a route, open the JAKH home screen rather than the first app.
patch(WebClient.prototype, {
    _loadDefaultApp() {
        return this.actionService.doAction("jakh_core.action_home", { clearBreadcrumbs: true });
    },
});
