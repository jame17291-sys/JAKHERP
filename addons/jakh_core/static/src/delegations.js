/** @odoo-module **/

import { Component, onWillStart, proxy, t, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { deserializeDate, formatDate } from "@web/core/l10n/dates";
import { listView } from "@web/views/list/list_view";
import { ListRenderer } from "@web/views/list/list_renderer";

/** What a delegation does not cover: approvals outside the approval rules, then the documents that keep
 * their own approval route (from the engine's bindings). */
export function notCovered(ownRoute) {
    return [
        _t("Time off"),
        _t("Expenses"),
        _t("Purchase order confirmation"),
        _t("Posting"),
        ...(ownRoute || []).map((label) => _t("%s (keeps its own approval route)", label)),
    ];
}

/** One line for a delegation the current user stands in for. */
export function standingInLine(row, format = (value) => formatDate(deserializeDate(value))) {
    const values = { away: row.away, start: format(row.date_from), end: format(row.date_to) };
    return row.status === "upcoming"
        ? _t("You will approve instead of %(away)s from %(start)s to %(end)s.", values)
        : _t("You approve instead of %(away)s until %(end)s (since %(start)s).", values);
}

/** Delegations (R44, 18 November 2026): what a delegation does, what it covers and what it does not, its
 * rules and safeguards, always visible above the list (and on the form). The covered documents come from
 * the approval engine's bindings (jakh.approval.delegation.get_guide), never from a fixed list here. */
export class JakhDelegationGuide extends Component {
    static template = "jakh_core.DelegationGuide";
    props = useProps({ record: t.object().optional(), readonly: t.boolean().optional() });
    state = proxy({ guide: null, failed: false });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onWillStart(() => this.load());
    }

    async load() {
        try {
            this.state.guide = await this.orm.call("jakh.approval.delegation", "get_guide", []);
        } catch {
            this.state.failed = true;
        }
    }

    get covered() { return this.state.guide?.covered || []; }
    get notCovered() { return notCovered(this.state.guide?.own_route); }
    get standingIn() { return (this.state.guide?.standing_in || []).map((row) => standingInLine(row)); }
    get article() { return this.state.guide?.article || null; }

    openArticle() {
        if (!this.article) return;
        return this.action.doAction("jakh_core.action_guides", { additionalContext: { jakh_article: this.article.key } });
    }
}

export class JakhDelegationListRenderer extends ListRenderer {
    static template = "jakh_core.DelegationListRenderer";
    static components = { ...ListRenderer.components, JakhDelegationGuide };
}

registry.category("views").add("jakh_delegation_list", { ...listView, Renderer: JakhDelegationListRenderer });
registry.category("view_widgets").add("jakh_delegation_guide", { component: JakhDelegationGuide });
