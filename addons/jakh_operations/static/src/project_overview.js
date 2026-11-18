/** @odoo-module **/
import { Component, onWillStart, onWillUpdateProps, proxy, t, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { kanbanView } from "@web/views/kanban/kanban_view";
import { KanbanRenderer } from "@web/views/kanban/kanban_renderer";
import { JakhProblemNumber } from "@jakh_core/problem_number";

/**
 * My Work > Projects (R44, 18 November 2026): one card per project with the figures the dashboard portfolio already
 * calculates (project.project.jakh_overview_card), red problem numbers from the shared rules, and a summary strip
 * over the projects the search shows. The menu and its window action are unchanged; only the kanban view is new.
 */

function locale() {
    return (user.context.lang || "en_US").replace("_", "-");
}

/** Money as on the dashboard: whole amounts below a million, then compact (AED 6.27M). */
export function overviewMoney(value, currency) {
    if (value === null || value === undefined) {
        return _t("Not enough data");
    }
    const compact = Math.abs(value) >= 1000000;
    return new Intl.NumberFormat(locale(), {
        style: "currency", currency: currency || "AED", minimumFractionDigits: 0, maximumFractionDigits: compact ? 2 : 0,
        ...(compact ? { notation: "compact" } : {}),
    }).format(value);
}

export function overviewPercent(value) {
    if (value === null || value === undefined) {
        return _t("Not enough data");
    }
    return `${new Intl.NumberFormat(locale(), { maximumFractionDigits: 1 }).format(value)}%`;
}

export function overviewIndex(value) {
    if (value === null || value === undefined) {
        return _t("Not enough data");
    }
    return new Intl.NumberFormat(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value);
}

/** A progress bar's width: the value clamped to 0–100% (the number beside it stays exact). */
export function barWidth(value) {
    if (value === null || value === undefined || Number.isNaN(value)) {
        return 0;
    }
    return Math.max(0, Math.min(100, value));
}

export function hiddenKindLabel(kind) {
    return { template: _t("Template"), internal: _t("Internal"), demo: _t("Demonstration only") }[kind] || "";
}

/** The three progress bars of a card: physical, certified (its problem, if any) and billed. */
export function cardBars(card) {
    const problems = card.health?.problems || {};
    return [
        { key: "physical", label: _t("Physical"), value: card.physical_percent, problem: null },
        { key: "certified", label: _t("Certified"), value: card.financial_percent, problem: problems.financial_percent || null },
        { key: "billed", label: _t("Billed to client"), value: card.billing_percent, problem: null },
    ];
}

export class JakhProjectOverviewCard extends Component {
    static template = "jakh_operations.ProjectOverviewCard";
    static components = { JakhProblemNumber };
    props = useProps({ record: t.object(), readonly: t.boolean().optional() });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
    }

    get card() {
        return this.props.record.data.jakh_overview_card || {};
    }

    get name() {
        return this.props.record.data.display_name || "";
    }

    problem(figure) {
        return this.card.health?.problems?.[figure] || null;
    }

    money(value) { return overviewMoney(value, this.card.currency); }
    percent(value) { return overviewPercent(value); }
    index(value) { return overviewIndex(value); }
    width(value) { return barWidth(value); }
    get bars() { return cardBars(this.card); }
    get hiddenLabel() { return hiddenKindLabel(this.card.hidden_kind); }

    async openProblem(problem) {
        const action = await this.orm.call("project.project", "action_jakh_open_problem", [[this.props.record.resId], problem.rule]);
        return this.action.doAction(action);
    }

    openRecords(ev, model, domain, name) {
        ev.stopPropagation();
        return this.action.doAction({
            type: "ir.actions.act_window", name, res_model: model, views: [[false, "list"], [false, "form"]],
            domain: [["project_id", "=", this.props.record.resId], ...domain], target: "current",
            context: { create: false },
        });
    }

    openExceptions(ev) {
        return this.openRecords(ev, "jakh.project.threshold.alert", [["state", "in", ["open", "escalated"]]], _t("Project exceptions"));
    }

    openActions(ev) {
        return this.openRecords(ev, "jakh.assurance.case", [["state", "not in", ["closed", "cancelled"]]], _t("Open quality and HSE actions"));
    }
}

registry.category("view_widgets").add("jakh_project_overview_card", { component: JakhProjectOverviewCard });

/** The strip above the cards: totals over the projects the search shows, each opening its records. */
export class JakhProjectOverviewStrip extends Component {
    static template = "jakh_operations.ProjectOverviewStrip";
    props = useProps({ domain: t.array() });
    state = proxy({ loading: true, error: false, data: null });
    request = 0;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onWillStart(() => this.load(this.props.domain));
        onWillUpdateProps((next) => {
            if (JSON.stringify(next.domain) !== JSON.stringify(this.props.domain)) {
                this.load(next.domain);
            }
        });
    }

    async load(domain) {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = false;
        try {
            const data = await this.orm.call("project.project", "get_jakh_overview_summary", [], { domain: [...(domain || [])] });
            if (request === this.request) { this.state.data = data; }
        } catch {
            if (request === this.request) { this.state.error = true; }
        } finally {
            if (request === this.request) { this.state.loading = false; }
        }
    }

    tileText(tile, currency) {
        return tile.unit === "count" ? new Intl.NumberFormat(locale()).format(tile.value) : overviewMoney(tile.value, currency);
    }

    tileProblem(tile) {
        return tile.problem ? { rule: "at_risk", reason: _t("%s projects are at risk or over budget", tile.value) } : null;
    }

    open(tile) {
        if (tile.action) { return this.action.doAction(tile.action); }
    }
}

export class JakhProjectOverviewRenderer extends KanbanRenderer {
    static template = "jakh_operations.ProjectOverviewRenderer";
    static components = { ...KanbanRenderer.components, JakhProjectOverviewStrip };
}

registry.category("views").add("jakh_project_overview_kanban", { ...kanbanView, Renderer: JakhProjectOverviewRenderer });
