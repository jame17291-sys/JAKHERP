/** @odoo-module **/

import { Component, onWillStart, proxy } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { formatFloat } from "@web/core/utils/numbers";

import { JakhHome } from "@jakh_core/home";
import { openAsk } from "./ask_panel";

/** The morning brief on the JAKH home screen (JA-27): up to five items with "Why this?", two
 * actions, Dismiss with undo, and "Not useful", which lowers that watch's weight for this person.
 * Every action is checked again on the server when clicked. */
export class JakhBrief extends Component {
    static template = "jakh_assistant.Brief";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({ items: [], loaded: false, why: {}, undo: null });
        onWillStart(async () => {
            try {
                const brief = await this.orm.silent.call("jakh.assistant.brief", "my_brief", []);
                this.state.items = brief.items || [];
            } catch {
                this.state.items = [];
            }
            this.state.loaded = true;
        });
    }

    amount(item) {
        return item.amount === null || item.amount === undefined ? "" : `AED ${formatFloat(item.amount, { digits: [false, 0] })}`;
    }

    toggleWhy(item) {
        this.state.why[item.id] = !this.state.why[item.id];
    }

    async act(item, action) {
        try {
            const result = await this.orm.call("jakh.assistant.brief", "act", [item.id, action.index]);
            if (result.question) {
                openAsk(result.question);
            } else if (result.action) {
                await this.action.doAction(result.action);
            }
        } catch (error) {
            this.notification.add(error?.data?.message || _t("This action is not available."), { type: "warning" });
        }
    }

    async dismiss(item, notUseful = false) {
        const result = await this.orm.call("jakh.assistant.brief", "dismiss", [item.id], { not_useful: notUseful });
        this.state.items = this.state.items.filter((row) => row.id !== item.id);
        this.state.undo = { item, status: result.undo, notUseful };
    }

    async undo() {
        const undo = this.state.undo;
        if (!undo) {
            return;
        }
        await this.orm.call("jakh.assistant.brief", "undo", [undo.item.id, undo.status]);
        this.state.items = [...this.state.items, undo.item];
        this.state.undo = null;
    }
}

JakhHome.components = { ...(JakhHome.components || {}), JakhBrief };
