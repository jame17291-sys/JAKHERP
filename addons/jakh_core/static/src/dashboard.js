import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { makeContext } from "@web/core/context";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { getFirstActionMenu, getModuleEntries } from "@jakh_core/navigation";
import { JakhProblemNumber } from "@jakh_core/problem_number";
import { JAKH_COLORS, JakhChart } from "@jakh_core/chart";
import { reorderHint, useReorder } from "@jakh_core/reorder";
import { browser } from "@web/core/browser/browser";

/** 9 December 2026: the role centre a system administrator last chose to view, kept in this browser only. */
const ROLE_VIEW_KEY = "jakh.dashboard.roleView.v1";

/** Default order of the role centre sections; the R44 project sections show only where the role centre has them. */
const BASE_SECTIONS = ["kpis", "gauges", "chart", "reminders", "reports"];
const PROJECT_SECTIONS = ["attention", "reminders", "kpis", "health", "pipeline", "outlook", "bids", "gauges", "chart", "reports"];

/** The page behind a counted figure, showing exactly the records it counted. */
export async function recordsAction(card) {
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
    return result;
}

export class JakhDashboard extends Component {
    static template = "jakh_core.Dashboard";
    static components = { JakhProblemNumber, JakhChart };
    props = useProps(standardActionServiceProps);
    state = proxy({ loading: true, error: "", showModules: false, projectOffsets: {}, period: null, editing: false, draft: null,
        dragging: null, announcement: "", roleFamily: browser.localStorage.getItem(ROLE_VIEW_KEY) || "",
        data: { cards: [], companies: [], portfolio: [], role_choices: [] } });
    periods = [
        { key: "month", label: _t("Month") },
        { key: "quarter", label: _t("Quarter") },
        { key: "year", label: _t("Year") },
        { key: "twelve_months", label: _t("12 months") },
    ];
    notMeasured = _t("Not enough data");
    refreshRevision = 0;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.menu = useService("menu");
        this.notification = useService("notification");
        // 9 December 2026: the sections can be dragged (or moved with the arrow keys) outside Personalise too; the
        // order is saved in the same per-user role-centre layout, keeping the sections the person has hidden.
        this.reorder = useReorder({
            root: ".jakh-role-grid",
            order: () => this.sectionOrder(this.state.data.role_centre),
            visible: () => this.visibleSections(this.state.data.role_centre),
            preview: (order) => { const rc = this.state.data.role_centre; rc.layout = { ...(rc.layout || {}), order }; },
            commit: (order) => this.saveSectionOrder(order),
            title: (section) => this.sectionLabel(section),
            announce: (text) => { this.state.announcement = text; },
            dragging: (section) => { this.state.dragging = section; },
        });
        this.reorderHint = reorderHint();
        // Show module navigation immediately while permission-scoped summaries load.
        onMounted(() => { this.refresh(); });
    }

    get modules() {
        return getModuleEntries(this.menu)
            .filter((entry) => entry.xmlid !== "jakh_core.menu_construction")
            .map((entry) => ({
                ...entry,
                destination: getFirstActionMenu(entry),
                summary: (entry.childrenTree || []).map((child) => child.name).join(" · "),
            }))
            .filter((entry) => entry.destination);
    }

    async refresh() {
        // Before the first answer there is no period: the server opens on the database's default one
        // (month to date; the last twelve months on a demonstration database) and says which it chose.
        await this.load(async () => {
            let data;
            try {
                data = await this.fetchDashboard(this.state.roleFamily);
            } catch (error) {
                // 10 December 2026: a chosen role centre that fails must not take the dashboard down with it, nor the
                // picker it was chosen in (the choice is kept in the browser, so every later visit failed too).
                if (!this.state.roleFamily) { throw error; }
                data = await this.fetchDashboard("");
                this.keepRole("");
                this.roleNotOpened();
            }
            const chosen = data?.role_centre?.period?.key;
            if (chosen && !this.state.period) {
                this.state.period = chosen;
            }
            return data;
        });
    }

    fetchDashboard(family) {
        return this.orm.call("jakh.dashboard", "get_data", [], {
            project_offsets: { ...this.state.projectOffsets }, project_limit: 20, period: this.state.period || false,
            role_family: family || false,
        });
    }

    /** Show only the newest response; `fetch` resolves to the complete dashboard data. */
    async load(fetch) {
        const revision = ++this.refreshRevision;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await fetch();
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

    async openCard(card) { return this.action.doAction(await recordsAction(card)); }

    openReport(report) { return this.action.doAction(report.action); }

    openProjectSetup() { return this.action.doAction('jakh_workflow.action_project_onboarding'); }

    // ---------------------------------------------------------------- role centre

    async setPeriod(period) {
        if (this.state.loading || period === this.state.period) { return; }
        this.state.period = period;
        // Only the role centre depends on the period: the cards and the project
        // portfolio stay as loaded instead of being recalculated.
        await this.load(async () => {
            const roleCentre = await this.orm.call("jakh.dashboard", "get_role_centre", [], {
                period, role_family: this.state.roleFamily || false });
            return { ...this.state.data, role_centre: roleCentre };
        });
    }

    /** A system administrator views another role's centre; only the role centre reloads. */
    async setRole(family) {
        if (this.state.loading) { return; }
        this.state.editing = false;
        await this.load(async () => {
            let roleCentre;
            try {
                roleCentre = await this.orm.call("jakh.dashboard", "get_role_centre", [], {
                    period: this.state.period || false, role_family: family || false });
            } catch {
                this.roleNotOpened(); // what was shown stays, and the choice is not kept
                return this.state.data;
            }
            this.keepRole(family);
            return { ...this.state.data, role_centre: roleCentre };
        });
    }

    keepRole(family) {
        this.state.roleFamily = family;
        if (family) { browser.localStorage.setItem(ROLE_VIEW_KEY, family); } else { browser.localStorage.removeItem(ROLE_VIEW_KEY); }
    }

    roleNotOpened() { this.notification.add(_t("That role centre could not be opened."), { type: "warning" }); }

    /** The role shown in the picker: the one chosen, else the one the server opened. */
    get shownRole() { return this.state.data.role_centre?.family || this.state.roleFamily || ""; }

    /** The sections this role centre has, in their default order (R44: projects and leadership add five). */
    defaultSections(rc) {
        if (!rc || !PROJECT_SECTIONS.some((key) => !BASE_SECTIONS.includes(key) && rc[key] !== undefined)) { return [...BASE_SECTIONS]; }
        return PROJECT_SECTIONS.filter((key) => BASE_SECTIONS.includes(key) || rc[key] !== undefined);
    }

    currentLayout(rc) { return this.state.editing ? this.state.draft : (rc.layout || {}); }

    sectionOrder(rc) {
        const defaults = this.defaultSections(rc);
        const saved = (this.currentLayout(rc).order || []).filter((key) => defaults.includes(key));
        return [...saved, ...defaults.filter((key) => !saved.includes(key))];
    }

    visibleSections(rc) { return this.sectionOrder(rc).filter((section) => !this.isHidden(rc, section)); }

    handleLabel(section) { return _t("Move: %s", this.sectionLabel(section)); }

    /** Save a dragged order with the hidden sections unchanged; saves run one after another so the last move wins. */
    saveSectionOrder(order) {
        const rc = this.state.data.role_centre;
        const layout = { order: [...order], hidden: [...(rc.layout?.hidden || [])] };
        rc.layout = layout;
        this.savingOrder = (this.savingOrder || Promise.resolve()).then(async () => {
            try {
                await this.orm.call("jakh.dashboard", "set_role_centre_layout", [rc.family, layout]);
            } catch {
                this.notification?.add(_t("Your layout could not be saved. It will reset when you reload the page."), { type: "warning" });
            }
        });
        return this.savingOrder;
    }

    isHidden(rc, section) { return (this.currentLayout(rc).hidden || []).includes(section); }

    sectionLabel(section) {
        return { kpis: _t("Key figures"), gauges: _t("Gauges"), chart: _t("Chart"), reminders: _t("Reminders"), reports: _t("Reports"),
            attention: _t("Needs attention today"), health: _t("Contract health"), outlook: _t("Contract outlook"),
            bids: _t("Open bids"), pipeline: _t("Bid pipeline by stage") }[section];
    }

    startPersonalise(rc) {
        this.state.draft = { order: this.sectionOrder(rc), hidden: [...(rc.layout?.hidden || [])] };
        this.state.editing = true;
    }

    toggleSection(section) {
        const hidden = this.state.draft.hidden;
        this.state.draft.hidden = hidden.includes(section) ? hidden.filter((key) => key !== section) : [...hidden, section];
    }

    moveSection(rc, section, direction) {
        const order = this.sectionOrder(rc);
        const index = order.indexOf(section);
        const target = index + direction;
        if (index < 0 || target < 0 || target >= order.length) { return; }
        [order[index], order[target]] = [order[target], order[index]];
        this.state.draft.order = order;
    }

    resetPersonalise(rc) { this.state.draft = { order: this.defaultSections(rc), hidden: [] }; }

    cancelPersonalise() { this.state.editing = false; this.state.draft = null; }

    async savePersonalise(rc) {
        const layout = { order: [...this.state.draft.order], hidden: [...this.state.draft.hidden] };
        await this.orm.call("jakh.dashboard", "set_role_centre_layout", [rc.family, layout]);
        rc.layout = layout;
        this.cancelPersonalise();
    }

    formatValue(value, unit, currency) {
        if (value === null || value === undefined) { return this.notMeasured; }
        const locale = user.context.lang?.replace("_", "-") || "en";
        if (unit === "currency") { return this.formatAmount(value, currency); }
        if (unit === "percent") { return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(value)}%`; }
        if (unit === "index") { return new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value); }
        if (unit === "days") { return _t("%s days", new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value)); }
        return new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value);
    }

    /** Card headline: whole amounts below a million, then compact (AED 6.27M). The exact value goes in the tooltip. */
    formatHeadline(value, unit, currency) {
        if (unit !== "currency" || value === null || value === undefined) { return this.formatValue(value, unit, currency); }
        const compact = Math.abs(value) >= 1000000;
        return new Intl.NumberFormat(user.context.lang?.replace("_", "-") || "en", {
            style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: compact ? 2 : 0,
            ...(compact ? { notation: "compact" } : {}),
        }).format(value);
    }

    /** A point on the gauge's half circle (centre 50,50) at value/max, radius r. */
    gaugePoint(value, maximum, radius = 40) {
        const fraction = Math.min(Math.max((value || 0) / (maximum || 1), 0), 1);
        const angle = Math.PI * fraction;
        return [Number((50 - radius * Math.cos(angle)).toFixed(2)), Number((50 - radius * Math.sin(angle)).toFixed(2))];
    }

    gaugeArc(value, maximum) {
        const [x, y] = this.gaugePoint(value, maximum);
        return `M10,50 A40,40 0 0 1 ${x},${y}`;
    }

    gaugeState(gauge) {
        if (gauge.value === null || gauge.value === undefined) { return "unknown"; }
        const met = gauge.good === "low" ? gauge.value <= gauge.target : gauge.value >= gauge.target;
        return met ? "good" : "bad";
    }

    gaugeLabel(gauge, currency) {
        return _t("%(label)s: %(value)s, target %(target)s", {
            label: gauge.label, value: gauge.value === null ? this.notMeasured : this.formatValue(gauge.value, gauge.unit, currency),
            target: this.formatValue(gauge.target, gauge.unit, currency),
        });
    }

    /** Bars or lines in a 320×150 box; negative values sit below the zero axis. */
    chartGeometry(chart) {
        if (chart._geometry) { return chart._geometry; }
        const series = chart.series || [];
        const count = Math.max(0, ...series.map((item) => item.points.length));
        const values = series.flatMap((item) => item.points.map((point) => point.value || 0));
        // Bars stand on zero; lines use their own range (with headroom) so movement stays visible.
        const bars = chart.kind === "bars";
        let low = bars ? Math.min(0, ...values) : Math.min(...values);
        let high = bars ? Math.max(0, ...values) : Math.max(...values);
        if (!bars) {
            const pad = ((high - low) || Math.abs(high) || 1) * 0.1;
            low -= pad;
            high += pad;
        }
        const span = (high - low) || 1;
        const y = (value) => Number((140 - ((value - low) / span) * 130).toFixed(2));
        const geometry = { zero: low <= 0 && high >= 0 ? y(0) : 140, bars: [], lines: [], labels: [] };
        const slot = count ? 320 / count : 320;
        if (chart.kind === "bars") {
            const width = (slot * 0.8) / Math.max(series.length, 1);
            series.forEach((item, seriesIndex) => item.points.forEach((point, index) => {
                const top = y(Math.max(point.value || 0, 0));
                const bottom = y(Math.min(point.value || 0, 0));
                geometry.bars.push({ series: seriesIndex, x: Number((index * slot + slot * 0.1 + seriesIndex * width).toFixed(2)),
                    y: top, width: Number(width.toFixed(2)), height: Number(Math.max(bottom - top, 0.5).toFixed(2)),
                    title: `${item.label} · ${point.label}: ${point.value}` });
            }));
        } else {
            const step = count > 1 ? 320 / (count - 1) : 0;
            geometry.lines = series.map((item) => item.points.map((point, index) => `${(index * step).toFixed(1)},${y(point.value || 0)}`).join(" "));
        }
        const labels = series[0]?.points.map((point) => point.label) || [];
        geometry.labels = labels.length > 6 ? [labels[0], labels[Math.floor(labels.length / 2)], labels[labels.length - 1]] : labels;
        Object.defineProperty(chart, "_geometry", { value: geometry, enumerable: false });
        return geometry;
    }

    chartRows(chart) {
        const series = chart.series || [];
        return (series[0]?.points || []).map((point, index) => ({
            label: point.label, values: series.map((item) => item.points[index]?.value ?? null),
        }));
    }


    formatChange(percent) {
        const value = new Intl.NumberFormat(user.context.lang?.replace("_", "-") || "en", {
            maximumFractionDigits: 1, signDisplay: "exceptZero",
        }).format(percent);
        return `${value}%`;
    }

    /**
     * Monthly totals as an SVG polyline in a 100×28 box (oldest on the left).
     * The last month is the current one so far, so "complete" stops before it
     * and "current" is the last segment, drawn dashed.
     */
    sparkPoints(trend, part = "all") {
        const values = (trend || []).map((point) => point.value);
        if (!values.length) { return ""; }
        const low = Math.min(...values, 0);
        const span = (Math.max(...values, 0) - low) || 1;
        const step = values.length > 1 ? 100 / (values.length - 1) : 0;
        const points = values.map((value, index) => `${(index * step).toFixed(1)},${(26 - ((value - low) / span) * 24).toFixed(1)}`);
        if (part === "complete") { return points.slice(0, -1).join(" "); }
        if (part === "current") { return points.length > 1 ? points.slice(-2).join(" ") : ""; }
        return points.join(" ");
    }

    trendLabel(kpi, currency) {
        return _t("Monthly totals, this month so far last: %s", (kpi.trend || []).map((point) => `${point.month} ${this.formatValue(point.value, kpi.unit || "currency", currency)}`).join(", "));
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
        if (value === null || value === undefined) { return _t("Not enough data"); }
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

    // ---------------------------------------------------------------- R44: red problem numbers

    /** The shared rules' problem on one figure of a portfolio row, or null (never one for "Not enough data"). */
    projectProblem(project, figure) {
        return project.health?.problems?.[figure] || null;
    }

    /** Open what explains a red number, in the project's company: CVR lines, the CVR or the certificates. */
    async openProblem(project, company, problem) {
        const action = await this.orm.call("jakh.construction.control", "action_open_problem", [project.id, problem.rule], {
            context: { ...user.context, allowed_company_ids: [company.company_id] },
        });
        return this.action.doAction(action);
    }

    openAction(item) {
        if (item?.action) { return this.action.doAction(item.action); }
    }

    /** A project named under "Needs attention today": its project page (or its form without figure access). */
    async openProject(project) {
        const action = await this.orm.call("project.project", "action_jakh_open_overview_page", [[project.id]]);
        return this.action.doAction(action);
    }

    // ---------------------------------------------------------------- R44: project manager and director sections

    statusClass(status) { return `jakh-status jakh-status-${status}`; }

    outlookSpec(outlook, currency) {
        return { kind: "bar", currency, unit: "currency", labels: outlook.months.map((month) => month.label), series: [
            { label: _t("Certified revenue"), values: outlook.months.map((month) => month.certified), color: JAKH_COLORS.teal },
            { label: _t("Approved cash-in forecast"), values: outlook.months.map((month) => month.forecast), color: JAKH_COLORS.orange },
        ] };
    }

    pipelineSpec(pipeline, currency) {
        return { kind: "bar", horizontal: true, currency, unit: "currency", labels: pipeline.rows.map((row) => row.label), series: [
            { label: _t("Open pipeline"), values: pipeline.rows.map((row) => row.total), color: JAKH_COLORS.teal },
            { label: _t("Probability 50% or more"), values: pipeline.rows.map((row) => row.likely), color: JAKH_COLORS.orange },
        ] };
    }

    /** Contract health: on track in teal, at risk in orange, over budget in red, not enough data muted. */
    healthSpec(health) {
        const colors = { on_track: JAKH_COLORS.teal, at_risk: JAKH_COLORS.orange, over_budget: JAKH_COLORS.red, not_enough_data: "#c3ccd0" };
        const rows = health.rows.filter((row) => row.count);
        return { kind: "doughnut", unit: "count", labels: rows.map((row) => row.label),
            series: [{ label: _t("Projects"), values: rows.map((row) => row.count), colors: rows.map((row) => colors[row.key]) }] };
    }

    winRate(bids) { return bids.win_rate === null || bids.win_rate === undefined ? this.notMeasured : this.formatValue(bids.win_rate, "percent"); }

    openProjectAlerts(company) {
        return this.openCard({ label: _t("Project exceptions"), action: "jakh_operations.action_project_threshold_alerts", domain: company.alert_domain });
    }
}

registry.category("actions").add("jakh_dashboard", JakhDashboard);
