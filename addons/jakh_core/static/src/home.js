/** @odoo-module **/

import { Component, onMounted, proxy, signal, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { debounce } from "@web/core/utils/timing";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { WebClient } from "@web/webclient/webclient";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { getFirstActionMenu, getModuleEntries, iconForMenu, normalizeSearch, searchMenus } from "@jakh_core/navigation";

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
    }

    get apps() {
        return getModuleEntries(this.menu).map((app) => ({
            app, icon: iconForMenu(app), destination: app.actionID ? app : getFirstActionMenu(app),
        })).filter((entry) => entry.destination);
    }

    get menuResults() {
        return this.state.query ? searchMenus(this.menu, this.state.query, 8) : [];
    }

    onInput(ev) {
        this.state.query = ev.target.value;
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
            this.state.query = "";
            this.state.records = [];
        }
    }

    openApp(entry) { return this.menu.selectMenu(entry.destination); }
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
        onMounted(() => {
            const area = this.areaMenu;
            if (area && this.menu.getCurrentApp()?.id !== area.id && this.menu.setCurrentMenu) {
                this.menu.setCurrentMenu(area);
            }
        });
    }

    get areaMenu() {
        const xmlid = this.props.action?.params?.menu_xmlid;
        return this.menu.getAll().find((menu) => menu.xmlid === xmlid);
    }

    get area() {
        const menu = this.areaMenu;
        return menu ? this.menu.getMenuAsTree(menu.id) : null;
    }

    get sections() {
        const leaves = (menu) => menu.childrenTree?.length
            ? menu.childrenTree.flatMap((child) => leaves(child)) : (menu.actionID ? [menu] : []);
        return (this.area?.childrenTree || []).map((section) => ({
            section, icon: iconForMenu(section),
            links: section.childrenTree?.length ? leaves(section) : [],
        })).filter((entry) => entry.section.actionID || entry.links.length);
    }

    open(menu) { return this.menu.selectMenu(menu); }
    iconFor(menu) { return iconForMenu(menu); }
}

registry.category("actions").add("jakh_home", JakhHome);
registry.category("actions").add("jakh_area", JakhArea);

// Documents in the menu search (Ctrl+K, then "/"): numbers and names across the ERP.
registry.category("command_categories").add("jakh_records", { namespace: "/", name: _t("Documents") }, { sequence: 30 });
registry.category("command_setup").add("/", {
    emptyMessage: _t("No menu or document found"),
    name: _t("menus and documents"),
    placeholder: _t("Search menus and documents (e.g. po: 00012)..."),
}, { force: true });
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
