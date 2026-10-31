/** @odoo-module **/

import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** Settings: enter the Anthropic API key. It goes straight to jakh.ai.admin.set_key (system
 * administrators only) and never through a settings record; the field is cleared after saving. */
export class JakhAiKey extends Component {
    static template = "jakh_ai.Key";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ busy: false, error: "", status: "", managed: false });
        this.value = "";
        onWillStart(async () => {
            const status = await this.orm.call("jakh.ai.admin", "key_status", []);
            this.state.status = status.text;
            this.state.managed = status.managed;
        });
    }

    onInput(ev) {
        this.value = ev.target.value;
    }

    async save(ev) {
        ev?.preventDefault?.();
        if (this.state.busy) {
            return;
        }
        if (!this.value.trim()) {
            this.state.error = _t("Paste the API key first.");
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const status = await this.orm.call("jakh.ai.admin", "set_key", [this.value]);
            this.value = "";
            this.state.status = status.text;
            await this.action.doAction({ type: "ir.actions.client", tag: "reload" });
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("The key could not be saved.");
        } finally {
            this.state.busy = false;
        }
    }

    cancel() {
        this.value = "";
        return this.action.doAction({ type: "ir.actions.act_window_close" });
    }
}

registry.category("actions").add("jakh_ai_set_key", JakhAiKey);
