/** @odoo-module **/
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { localization } from "@web/core/l10n/localization";
import { _t } from "@web/core/l10n/translation";

export class ProjectWorkspace extends Component {
    static template = "jakh_operations.ProjectWorkspace";
    props = useProps(standardActionServiceProps);
    state = proxy({ loading: true, data: null, error: false, question: "margin" });
    request = 0;
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.projectId = this.props.action.params?.project_id ?? this.props.action.context?.active_id;
        onWillStart(() => this.load());
    }
    async load() {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = false;
        try {
            if (!Number.isInteger(this.projectId) || this.projectId <= 0) throw new Error("scope");
            const data = await this.orm.call("project.project", "get_jakh_project_workspace", [[this.projectId]]);
            if (request === this.request) this.state.data = data;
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
