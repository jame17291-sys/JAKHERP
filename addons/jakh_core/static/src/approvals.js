/** @odoo-module **/

import { Component, onWillStart, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** Asks for the reason before a rejection is recorded (demo test 18 Dec 2026, item 16: a forecast was
 * rejected at one click with no confirmation and no reason). The reason goes on the document's history. */
export class JakhRejectDialog extends Component {
    static template = "jakh_core.RejectDialog";
    static components = { Dialog };

    setup() {
        this.props = useProps({ close: t.function([]), title: t.string(), confirm: t.function([t.string()]) });
        this.state = proxy({ reason: "", busy: false });
    }

    async reject() {
        const reason = this.state.reason.trim();
        if (!reason || this.state.busy) return;
        this.state.busy = true;
        try {
            await this.props.confirm(reason);
        } finally {
            this.state.busy = false;
        }
        this.props.close();
    }
}

/** My Approvals: every document waiting for the current user, across the ERP, and the
 * user's own submissions with who they now wait for. Decisions run the document's own
 * buttons, so every check of the document still applies. */
export class JakhApprovals extends Component {
    static template = "jakh_core.Approvals";
    props = useProps(standardActionServiceProps);
    state = proxy({ tab: "waiting", waiting: [], mine: [], loading: true, error: "", selected: {}, busy: false, messages: {}, query: "" });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notHereTitle = _t("Open the item to do this; it has its own steps.");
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

    get all() { return this.state.tab === "waiting" ? this.state.waiting : this.state.mine; }
    /** Every word typed must be in the document, its type, project, step or person. */
    matching(rows) {
        const words = this.state.query.toLowerCase().split(/\s+/).filter(Boolean);
        if (!words.length) return rows;
        return rows.filter((row) => {
            const text = [row.name, row.type, row.project, row.step, row.rule, row.submitted_by, row.waiting_for].join(" ").toLowerCase();
            return words.every((word) => text.includes(word));
        });
    }
    get rows() { return this.matching(this.all); }
    // Only rows that can be seen are approved together.
    get selectedRows() { return this.matching(this.state.waiting).filter((row) => this.state.selected[this.key(row)]); }
    get allSelected() { return this.rows.length > 0 && this.selectedRows.length === this.rows.length; }

    toggle(row) { this.state.selected[this.key(row)] = !this.state.selected[this.key(row)]; }
    toggleAll() {
        const value = !this.allSelected;
        for (const row of this.rows) this.state.selected[this.key(row)] = value;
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

    async decide(rows, method, context = {}) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.messages = {};
        try {
            for (const row of rows) {
                try {
                    await this.orm.call(row.model, method, [[row.id]], { context });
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
    reject(row) {
        this.dialog.add(JakhRejectDialog, {
            title: row.name || "",
            confirm: (reason) => this.decide([row], "action_reject", { jakh_reject_reason: reason }),
        });
    }
    sendBack(row) { return this.decide([row], "action_jakh_return"); }
    approveSelected() { return this.decide(this.selectedRows, "action_approve"); }
    openRules() { return this.action.doAction("jakh_core.action_approval_delegations"); }
}

registry.category("actions").add("jakh_approvals", JakhApprovals);
