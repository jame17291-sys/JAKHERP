/** @odoo-module **/

import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** My Approvals: every document waiting for the current user, across the ERP, and the
 * user's own submissions with who they now wait for. Decisions run the document's own
 * buttons, so every check of the document still applies. */
export class JakhApprovals extends Component {
    static template = "jakh_core.Approvals";
    props = useProps(standardActionServiceProps);
    state = proxy({ tab: "waiting", waiting: [], mine: [], loading: true, error: "", selected: {}, busy: false, messages: {} });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onWillStart(() => this.load());
    }

    key(row) { return `${row.model}-${row.id}`; }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const inbox = await this.orm.call("jakh.approval.inbox", "get_inbox", []);
            this.state.waiting = inbox.waiting;
            this.state.mine = inbox.mine;
            this.state.selected = {};
        } catch (error) {
            this.state.error = error.data?.message || error.message || _t("Approvals could not be loaded.");
        } finally {
            this.state.loading = false;
        }
    }

    get rows() { return this.state.tab === "waiting" ? this.state.waiting : this.state.mine; }
    get selectedRows() { return this.state.waiting.filter((row) => this.state.selected[this.key(row)]); }
    get allSelected() { return this.state.waiting.length > 0 && this.selectedRows.length === this.state.waiting.length; }

    toggle(row) { this.state.selected[this.key(row)] = !this.state.selected[this.key(row)]; }
    toggleAll() {
        const value = !this.allSelected;
        for (const row of this.state.waiting) this.state.selected[this.key(row)] = value;
    }

    formatAmount(row) {
        if (row.amount === false || row.amount === undefined) return "";
        try {
            return new Intl.NumberFormat(user.context.lang?.replace("_", "-") || "en", { style: "currency", currency: row.currency }).format(row.amount);
        } catch {
            return String(row.amount);
        }
    }

    open(row) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: row.model, res_id: row.id, views: [[false, "form"]], target: "current" });
    }

    async decide(rows, method) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.messages = {};
        try {
            for (const row of rows) {
                try {
                    await this.orm.call(row.model, method, [[row.id]]);
                } catch (error) {
                    this.state.messages[this.key(row)] = error.data?.message || error.message || _t("This decision could not be recorded.");
                }
            }
        } finally {
            this.state.busy = false;
        }
        const failed = { ...this.state.messages };
        await this.load();
        this.state.messages = failed;
    }

    approve(row) { return this.decide([row], "action_approve"); }
    reject(row) { return this.decide([row], "action_reject"); }
    sendBack(row) { return this.decide([row], "action_jakh_return"); }
    approveSelected() { return this.decide(this.selectedRows, "action_approve"); }
    openRules() { return this.action.doAction("jakh_core.action_approval_delegations"); }
}

registry.category("actions").add("jakh_approvals", JakhApprovals);
