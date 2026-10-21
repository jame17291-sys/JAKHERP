import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { makeContext } from "@web/core/context";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { getFirstActionMenu, getModuleEntries } from "@jakh_core/navigation";

export class JakhDashboard extends Component {
    static template = "jakh_core.Dashboard";
    props = useProps(standardActionServiceProps);
    state = proxy({ loading: true, error: "", showModules: false, projectOffsets: {}, data: { cards: [], companies: [], portfolio: [] } });
    refreshRevision = 0;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.menu = useService("menu");
        // Show module navigation immediately while permission-scoped summaries load.
        onMounted(() => { this.refresh(); });
    }

    get modules() {
        return getModuleEntries(this.menu)
            .filter((entry) => entry.xmlid !== "jakh_core.menu_dashboard")
            .map((entry) => ({
                ...entry,
                destination: getFirstActionMenu(entry),
                summary: (entry.childrenTree || []).map((child) => child.name).join(" · "),
            }))
            .filter((entry) => entry.destination);
    }

    async refresh() {
        const revision = ++this.refreshRevision;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("jakh.dashboard", "get_data", [], {
                project_offsets: { ...this.state.projectOffsets }, project_limit: 20,
            });
            if (revision === this.refreshRevision) {
                this.state.data = data;
            }
        } catch (error) {
            if (revision === this.refreshRevision) {
                this.state.error = error.message || _t("Dashboard could not be loaded.");
            }
        } finally {
            if (revision === this.refreshRevision) {
                this.state.loading = false;
            }
        }
    }

    async openCard(card) {
        // Resolve the existing native action rather than recreating a second router.
        const result = await rpc("/web/action/load", { action_id: card.action });
        result.domain = card.domain;
        result.name = card.label;
        // Native sample rows are illustrative, not contributors to this KPI.
        result.useSampleModel = false;
        result.help = _t("No records match this indicator for your selected companies.");
        result.context = makeContext([result.context || {}], user.context);
        // A saved default filter must not silently narrow a KPI's contributing records.
        for (const key of Object.keys(result.context)) {
            if (key.startsWith("search_default_")) {
                delete result.context[key];
            }
        }
        result.context.search_disable_custom_filters = true;
        return this.action.doAction(result);
    }

    openReport(report) { return this.action.doAction(report.action); }

    formatChange(percent) {
        const value = new Intl.NumberFormat(user.context.lang?.replace("_", "-") || "en", {
            maximumFractionDigits: 1, signDisplay: "exceptZero",
        }).format(percent);
        return `${value}%`;
    }

    /** Six monthly totals as an SVG polyline in a 100×28 box (oldest on the left). */
    sparkPoints(trend) {
        const values = (trend || []).map((point) => point.value);
        if (!values.length) { return ""; }
        const low = Math.min(...values, 0);
        const span = (Math.max(...values, 0) - low) || 1;
        const step = values.length > 1 ? 100 / (values.length - 1) : 0;
        return values.map((value, index) => `${(index * step).toFixed(1)},${(26 - ((value - low) / span) * 24).toFixed(1)}`).join(" ");
    }

    trendLabel(kpi, currency) {
        return _t("Last six months: %s", (kpi.trend || []).map((point) => `${point.month} ${this.formatAmount(point.value, currency)}`).join(", "));
    }

    openModule(module) { return this.menu.selectMenu(module.destination); }

    toggleModules() { this.state.showModules = !this.state.showModules; }

    async pageProjects(company, direction) {
        if (this.state.loading || ![-1, 1].includes(direction)
                || (direction === -1 && !company.has_previous)
                || (direction === 1 && !company.has_next)) return;
        this.state.projectOffsets[String(company.company_id)] = Math.max(0, company.offset + direction * company.limit);
        await this.refresh();
    }

    formatAmount(amount, currency) {
        return new Intl.NumberFormat(user.context.lang?.replace("_", "-") || "en", {
            style: "currency", currency, maximumFractionDigits: 2,
        }).format(amount);
    }

    formatIndex(value, percent = false) {
        if (value === null || value === undefined) { return _t("Undefined"); }
        return new Intl.NumberFormat(user.context.lang?.replace("_", "-") || "en", {
            maximumFractionDigits: percent ? 2 : 4,
        }).format(value) + (percent ? "%" : "");
    }

    async openConstruction(project, company) {
        const action = await this.orm.call("jakh.construction.report", "action_open_for_project", [project.id], {
            context: { ...user.context, allowed_company_ids: [company.company_id] },
        });
        return this.action.doAction(action);
    }

    openProjectAlerts(company) {
        return this.openCard({ label: _t("Project exceptions"), action: "jakh_operations.action_project_threshold_alerts", domain: company.alert_domain });
    }
}

registry.category("actions").add("jakh_dashboard", JakhDashboard);
