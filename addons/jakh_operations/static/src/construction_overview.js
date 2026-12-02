/** @odoo-module **/
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { localization } from "@web/core/l10n/localization";
import { patch } from "@web/core/utils/patch";
import { SpreadsheetDashboardAction } from "@spreadsheet_dashboard/bundle/dashboard_action/dashboard_action";

export function comparisonRows(data) {
    if (!data) return [];
    if (data.code === "D4") {
        const places = new Map();
        for (const row of data.rows) {
            const key = row.detail_key ?? row.detail;
            const item = places.get(key) || { key, name: row.detail, value: 0 };
            item.value++; places.set(key, item);
        }
        return [...places.values()].sort((a, b) => b.value - a.value).slice(0, 6);
    }
    return data.rows.filter(row => Object.values(row.values).some(value => value !== 0)).slice(0, 6).map(row => ({
        key: row.key, name: row.name, row, value: row.values[data.columns[0].key],
        secondary: data.columns[1] ? row.values[data.columns[1].key] : null,
    }));
}

export class ConstructionOverview extends Component {
    static template = "jakh_operations.ConstructionOverview";
    props = useProps({ dashboardId: Number, onSelect: Function });
    state = proxy({ loading: true, error: false, data: null, query: "", projectId: false, page: 1 });
    request = 0;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onWillStart(() => this.load());
    }

    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = false;
        try {
            const data = await this.orm.call("spreadsheet.dashboard", "get_jakh_construction_overview",
                [this.props.dashboardId, this.state.projectId]);
            if (request === this.request) this.state.data = data;
        } catch {
            if (request === this.request) this.state.error = _t("We could not load this overview. Please try again.");
        } finally {
            if (request === this.request) this.state.loading = false;
        }
    }

    get comparison() { return comparisonRows(this.state.data); }
    get chartMax() {
        return Math.max(1, ...this.comparison.flatMap(row => [Math.abs(row.value), Math.abs(row.secondary || 0)]));
    }
    get filteredRows() {
        const query = this.state.query.trim().toLocaleLowerCase();
        return (this.state.data?.rows || []).filter(row => `${row.name} ${row.detail || ""}`.toLocaleLowerCase().includes(query));
    }
    get shownRows() { return this.filteredRows.slice((this.state.page - 1) * 25, this.state.page * 25); }
    get pages() { return Math.max(1, Math.ceil(this.filteredRows.length / 25)); }
    changePage(delta) { this.state.page = Math.min(this.pages, Math.max(1, this.state.page + delta)); }
    get showEmpty() { return !this.state.data?.rows.length; }

    isProjectRow(row) { return Number(row.key) > 0; }
    /** A problem figure: flagged by the server, or (the original rule) overdue actions above zero. */
    isDanger(kpi) { return Boolean(kpi.danger) || (kpi.key === "overdue" && kpi.value > 0); }
    sectionMax(section) {
        return Math.max(1, ...section.rows.flatMap(row => [Math.abs(row.value || 0), Math.abs(row.secondary || 0)]));
    }
    number(value, compact = false) {
        if (value === null || value === undefined) return "—";
        const locale = (localization.code || "en_US").replace("_", "-");
        return new Intl.NumberFormat(locale, {
            notation: compact && Math.abs(value) >= 10000 ? "compact" : "standard",
            maximumFractionDigits: compact ? 2 : this.state.data?.monetary ? 2 : 2,
        }).format(value);
    }
    updatedTime() {
        const raw = this.state.data?.generated_at;
        if (!raw) return "";
        const value = new Date(raw.replace(" ", "T") + "Z");
        return value.toLocaleTimeString((localization.code || "en_US").replace("_", "-"), { hour: "2-digit", minute: "2-digit" });
    }
    choose(id) { this.props.onSelect(id); }
    projectChanged(event) {
        this.state.projectId = Number(event.target.value) || false;
        this.state.page = 1;
        return this.load();
    }
    search(event) { this.state.query = event.target.value; this.state.page = 1; }
    openLabel(name) { return _t("Open records: %s", name); }
    openProjectOverview(row) {
        if (this.state.loading || !["D1", "D2", "D5"].includes(this.state.data?.code)) return;
        const projectId = Number(row.key);
        if (!Number.isInteger(projectId) || projectId <= 0) return;
        return this.action.doAction({ type: "ir.actions.client", tag: "jakh_project_workspace",
            name: _t("Project overview"), params: { project_id: projectId },
            context: { active_id: projectId, active_model: "project.project" } });
    }
    openKpi(kpi) { return this.openSource({ domain: kpi.domain || this.state.data.domain, model: kpi.model, title: kpi.label }); }
    openSource(row = null) {
        if (this.state.loading) return;
        const data = this.state.data;
        return this.action.doAction({ type: "ir.actions.act_window", name: row?.title || data.name, res_model: row?.model || data.model,
            views: [[false, "list"], [false, "form"]], domain: row?.domain || data.domain, target: "current" });
    }
    openSpreadsheet() {
        return this.action.doAction({ type: "ir.actions.client", tag: "action_spreadsheet_dashboard",
            name: this.state.data.name, params: { dashboard_id: this.props.dashboardId, jakh_spreadsheet_detail: true } });
    }
}

patch(SpreadsheetDashboardAction, {
    components: { ...SpreadsheetDashboardAction.components, ConstructionOverview },
});
