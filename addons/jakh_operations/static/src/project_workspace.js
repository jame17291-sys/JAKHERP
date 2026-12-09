/** @odoo-module **/
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { localization } from "@web/core/l10n/localization";
import { _t } from "@web/core/l10n/translation";
import { JakhProblemNumber } from "@jakh_core/problem_number";
import { JAKH_COLORS, JakhChart } from "@jakh_core/chart";
import { moveKey, orderKeys, reorderHint, sameOrder, useReorder } from "@jakh_core/reorder";

const COST_TYPE_COLORS = { labour: JAKH_COLORS.teal, material: JAKH_COLORS.orange, subcontract: "#2f8f83", equipment: "#334155",
    preliminaries: "#9cb7b1", overhead: "#b98a4a", other: "#94a3b8", unallocated: "#cbd5e1" };
const BILLING_LINES_SHOWN = 8;

/**
 * The reports on the project overview, in their standard order. Each user can drag them into their own order, saved
 * on their user (res.users.jakh_workspace_order, the same on every device and project), never on the project. Width
 * is in grid columns of four: narrow 1, wide 2, full 4, so the standard order reproduces the R44 three-up layout.
 */
export const WORKSPACE_REPORTS = [
    { key: "todo", width: "narrow" }, { key: "status", width: "wide" }, { key: "costs", width: "narrow" },
    { key: "lines", width: "narrow" }, { key: "billing", width: "wide" }, { key: "links", width: "narrow" },
    { key: "wip", width: "full" }, { key: "attention", width: "full" }, { key: "figures", width: "full" },
    { key: "questions", width: "full" }, { key: "journey", width: "full" }, { key: "forecast", width: "full" },
    { key: "sources", width: "full" },
];
const PAGE_REPORTS = new Set(["todo", "status", "costs", "lines", "billing", "links", "wip"]);
const DEFAULT_ORDER = WORKSPACE_REPORTS.map((report) => report.key);

/** A saved order with unknown or repeated keys dropped and reports added later in their standard place. */
export function reportOrder(saved) { return orderKeys(saved, DEFAULT_ORDER); }

/** The order with one report moved to a new index (clamped to the list). */
export const moveReport = moveKey;

export { sameOrder };

/** Compact money for headlines (AED 1.13M), exact below a million. */
export function compactMoney(value, currency) {
    const compact = Math.abs(value) >= 1000000;
    return new Intl.NumberFormat((localization.code || "en_US").replace("_", "-"), {
        style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: compact ? 2 : 0,
        ...(compact ? { notation: "compact" } : {}),
    }).format(value);
}

/**
 * The project status headline (R44): one sentence from the project's own figures by fixed rules (cost against the
 * revised budget, schedule from SPI). It is never written by an AI and never states more than the figures.
 */
export function projectHeadline(headline, currency) {
    const values = { project: headline.project, amount: headline.overrun === null || headline.overrun === undefined ? "" : compactMoney(headline.overrun, currency),
        spi: headline.spi === null || headline.spi === undefined ? "" : new Intl.NumberFormat((localization.code || "en_US").replace("_", "-"), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(headline.spi) };
    const sentences = {
        over: {
            behind: _t("%(project)s is %(amount)s over budget and behind schedule (SPI %(spi)s).", values),
            on_track: _t("%(project)s is %(amount)s over budget; the schedule is on track (SPI %(spi)s).", values),
            unknown: _t("%(project)s is %(amount)s over budget; there is not enough progress data to judge the schedule.", values),
        },
        within: {
            behind: _t("%(project)s is within its revised budget but behind schedule (SPI %(spi)s).", values),
            on_track: _t("%(project)s is within its revised budget and on schedule (SPI %(spi)s).", values),
            unknown: _t("%(project)s is within its revised budget; there is not enough progress data to judge the schedule.", values),
        },
        no_budget: {
            behind: _t("%(project)s has no positive revised budget yet and is behind schedule (SPI %(spi)s).", values),
            on_track: _t("%(project)s has no positive revised budget yet; the schedule is on track (SPI %(spi)s).", values),
            unknown: _t("%(project)s has no positive revised budget or approved progress to judge yet.", values),
        },
    };
    return sentences[headline.cost][headline.schedule];
}

export class ProjectWorkspace extends Component {
    static template = "jakh_operations.ProjectWorkspace";
    static components = { JakhProblemNumber, JakhChart };
    props = useProps(standardActionServiceProps);
    state = proxy({ loading: true, data: null, error: false, question: "margin", allLines: false,
        order: DEFAULT_ORDER, dragging: null, announcement: "" });
    request = 0;
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.projectId = this.props.action.params?.project_id ?? this.props.action.context?.active_id;
        onWillStart(() => this.load());
        // The drag and keyboard mechanics are shared with every dashboard (jakh_core/reorder.js).
        this.reorder = useReorder({
            root: ".jakh-project-workspace",
            order: () => this.state.order,
            visible: () => this.reports.map((report) => report.key),
            preview: (order) => { this.state.order = order; },
            commit: (order) => this.saveOrder(order),
            title: (key) => this.reportTitles[key],
            moved: (title, position, total) => _t("%s is now report %s of %s.", title, position, total),
            announce: (text) => { this.state.announcement = text; },
            dragging: (key) => { this.state.dragging = key; },
        });
    }
    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = false;
        try {
            if (!Number.isInteger(this.projectId) || this.projectId <= 0) throw new Error("scope");
            const data = await this.orm.call("project.project", "get_jakh_project_workspace", [[this.projectId]]);
            if (request === this.request) {
                this.state.data = data;
                if (!this.reorder?.drag) this.state.order = reportOrder(data.report_order);
            }
        } catch {
            if (request === this.request) this.state.error = _t("This project overview could not be loaded. Check your company and access, then try again.");
        } finally {
            if (request === this.request) this.state.loading = false;
        }
    }
    money(value) {
        if (value === null || value === undefined) return _t("Not available");
        const rawDigits = this.state.data.currency_digits;
        const digits = Number.isInteger(rawDigits) && rawDigits >= 0 && rawDigits <= 20 ? rawDigits : 2;
        return new Intl.NumberFormat((localization.code || "en_US").replace("_", "-"), {
            style: "currency", currency: this.state.data.currency,
            minimumFractionDigits: digits, maximumFractionDigits: digits,
        }).format(value);
    }
    amount(value) {
        if (value === null || value === undefined) return _t("Not available");
        const rawDigits = this.state.data.currency_digits;
        const digits = Number.isInteger(rawDigits) && rawDigits >= 0 && rawDigits <= 20 ? rawDigits : 2;
        return new Intl.NumberFormat((localization.code || "en_US").replace("_", "-"), {
            minimumFractionDigits: digits, maximumFractionDigits: digits,
        }).format(value);
    }
    get needsAttention() {
        const d = this.state.data;
        return Boolean(d && (d.tasks.length || d.stale_count || d.cards.some(card => card.key === "forecast_margin" && card.value !== null && card.value < 0)));
    }
    reviewForecasts() {
        const target = this.state.data.sources.find(item => item.action?.res_model === "jakh.project.forecast");
        return this.open(target);
    }
    open(item) { if (!this.state.loading && item?.action) return this.action.doAction(item.action); }
    async prepareApplication(contract) {
        if (this.state.loading || !contract.can_prepare || this.preparing) return;
        this.preparing = true;
        try {
            const action = await this.orm.call("project.project", "action_jakh_prepare_application", [[this.projectId], contract.id]);
            return await this.action.doAction(action);
        } finally { this.preparing = false; }
    }
    openProject() {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "project.project",
            res_id: this.projectId, views: [[false, "form"]], target: "current" });
    }
    question(key) { this.state.question = key; }

    // ------------------------------------------------------------------ Report order (drag and drop)

    /** Show the new order at once and save it on the user; saves run one after another so the last move wins. */
    saveOrder(order) {
        this.state.order = order;
        const saved = sameOrder(order, DEFAULT_ORDER) ? [] : [...order];
        this.saving = (this.saving || Promise.resolve()).then(async () => {
            try {
                await this.orm.call("project.project", "set_jakh_workspace_order", [saved]);
            } catch {
                this.notification?.add(_t("Your report order could not be saved. It will reset when you leave this page."), { type: "warning" });
            }
        });
        return this.saving;
    }

    get customLayout() { return !sameOrder(this.state.order, DEFAULT_ORDER); }

    resetLayout() {
        this.saveOrder(DEFAULT_ORDER);
        this.state.announcement = _t("The reports are back in their standard order.");
    }

    /** Reports in the user's order; the project page reports only when the page itself is available. */
    get reports() {
        const widths = Object.fromEntries(WORKSPACE_REPORTS.map((report) => [report.key, report.width]));
        return this.state.order.filter((key) => this.page || !PAGE_REPORTS.has(key))
            .map((key) => ({ key, width: widths[key], title: this.reportTitles[key] }));
    }

    get reportTitles() {
        return { todo: _t("Your to-do"), status: _t("Project status"), costs: _t("Project costs by cost type"),
            lines: _t("Progress billing by BOQ line"), billing: _t("Earned value and billing"), links: _t("Quick links"),
            wip: _t("Work in progress by WBS"), attention: _t("Needs attention"), figures: _t("Project figures"),
            questions: _t("Understand your figures"), journey: _t("From verified work to collection"),
            forecast: _t("What is behind the forecast?"), sources: _t("Source records and month-end evidence") };
    }

    handleLabel(report) { return _t("Move report: %s", report.title); }

    get handleHint() { return reorderHint(); }

    onHandleKey(ev, key) { return this.reorder.onHandleKey(ev, key); }

    startDrag(ev, key) { return this.reorder.startDrag(ev, key); }

    // ------------------------------------------------------------------ R44 project page

    get page() { return this.state.data?.page; }

    get headline() { return projectHeadline(this.page.headline, this.state.data.currency); }

    /** Problems beyond the headline's own cost and schedule sentence, each with its reason. */
    get otherProblems() {
        const problems = this.page?.health?.problems || {};
        return Object.entries(problems).filter(([figure]) => !(figure === "forecast_final_cost" && this.page.headline.cost === "over")
            && figure !== "schedule_performance_index").map(([figure, problem]) => ({ figure, ...problem }));
    }

    compact(value) {
        if (value === null || value === undefined) return _t("Not available");
        return compactMoney(value, this.state.data.currency);
    }

    percent(value) {
        if (value === null || value === undefined) return _t("Not enough data");
        return `${new Intl.NumberFormat((localization.code || "en_US").replace("_", "-"), { maximumFractionDigits: 1 }).format(value)}%`;
    }

    barWidth(value) { return value === null || value === undefined ? 0 : Math.max(0, Math.min(100, value)); }

    get billingLines() {
        const rows = this.page?.progress_billing || [];
        return this.state.allLines ? rows : rows.slice(0, BILLING_LINES_SHOWN);
    }

    get moreBillingLines() { return Math.max(0, (this.page?.progress_billing || []).length - BILLING_LINES_SHOWN); }

    toggleLines() { this.state.allLines = !this.state.allLines; }

    get linesToggleLabel() {
        return this.state.allLines ? _t("Show the top lines") : _t("Show all %s lines", (this.page?.progress_billing || []).length);
    }

    get costChartLabel() { return _t("Project costs by cost type"); }

    overdueText(item) { return _t("%s overdue", item.overdue); }

    costSpec() {
        const rows = this.page.cost_types.rows;
        return { kind: "doughnut", unit: "currency", currency: this.state.data.currency, labels: rows.map((row) => row.label),
            series: [{ label: _t("Posted cost"), values: rows.map((row) => row.amount), colors: rows.map((row) => COST_TYPE_COLORS[row.key] || JAKH_COLORS.slate) }] };
    }

    costColor(row) { return COST_TYPE_COLORS[row.key] || JAKH_COLORS.slate; }

    /** Open what explains a red number (CVR lines, the CVR or the certificates), or the CVR itself. */
    async openProblem(problem) {
        const action = await this.orm.call("jakh.construction.control", "action_open_problem", [this.projectId, problem.rule]);
        return this.action.doAction(action);
    }

    openLink(link) {
        if (link.rule) return this.openProblem(link);
        return this.open(link);
    }

    wipTotal(key) { return (this.page?.wip || []).reduce((sum, row) => sum + (row[key] || 0), 0); }
    get questions() {
        return [{ key: "margin", label: _t("Why does forecast margin differ from budget?") },
            { key: "billing", label: _t("What is waiting to be billed?") },
            { key: "movement", label: _t("What changed since the approved month end?") },
            { key: "wip", label: _t("What does the latest WIP show?") }];
    }
    get explanation() {
        const d = this.state.data;
        if (!d?.has_basis) return _t("Add and review the project budget and contract basis before interpreting these figures.");
        if (d.has_contract_basis === false && ["margin", "movement"].includes(this.state.question)) return _t("There is no active or closed contract basis for the project. Ask Finance to review the contract configuration before interpreting profit.");
        if (this.state.question === "margin") return _t(
            "Forecast margin differs from the revised-budget margin by %s. Approved revenue is unchanged in this comparison; the movement comes from forecast final cost versus revised budget. Review the WBS basis below before deciding.", this.money(d.margin_movement));
        if (this.state.question === "billing") return _t(
            "Certified value less posted gross billing is %s. This is a certification-to-billing comparison, not cash due. Use the journey to review applications, approved certificates and draft invoices; advances, retention, taxes and credits need their own review.", this.money(d.certified_not_billed));
        if (this.state.question === "movement") {
            if (!d.previous_margin?.available) return _t("There is no comparable approved month-end basis available. A change is not inferred from missing history.");
            const p = d.previous_margin;
            return _t("Compared with the approved month end %s, approved revenue changed by %s and forecast final cost changed by %s. The resulting forecast margin change is %s. Review changes and cost forecasts in the source records.", p.period, this.money(p.revenue_change), this.money(p.cost_change), this.money(p.margin_change));
        }
        if (!d.wip.available) return _t("There is no approved month-end snapshot with WIP detail available to you. WIP is not assumed to be zero.");
        return _t("The approved snapshot for %s shows earned revenue of %s and billing of %s. This is the approved month-end reporting basis, not an instruction to post revenue or a measure of cash collected.",
            d.wip.period, this.money(d.wip.earned), this.money(d.wip.billed));
    }
}
registry.category("actions").add("jakh_project_workspace", ProjectWorkspace);
