/** @odoo-module **/

import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** "Add a watch" (JA-99): plain words become a watch from a template, shown for confirmation first.
 * Nothing is watched until the person confirms; a request no template fits gets a plain answer. */
export class JakhWatches extends Component {
    static template = "jakh_assistant.Watches";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.isRtl = (user.context.lang || "").startsWith("ar");
        this.state = proxy({ watches: [], words: "", proposal: null, error: "", busy: false });
        onWillStart(() => this.load());
    }

    get dir() {
        return this.isRtl ? "rtl" : "ltr";
    }

    async load() {
        this.state.watches = await this.orm.call("jakh.assistant.watch", "my_watches", []);
    }

    async interpret() {
        this.state.busy = true;
        this.state.error = "";
        this.state.proposal = null;
        try {
            this.state.proposal = await this.orm.call("jakh.assistant.watch", "interpret", [this.state.words]);
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("That could not be understood.");
        } finally {
            this.state.busy = false;
        }
    }

    async confirm() {
        const proposal = this.state.proposal;
        try {
            await this.orm.call("jakh.assistant.watch", "add_confirmed", [proposal.name, proposal.template, proposal.params]);
            this.state.proposal = null;
            this.state.words = "";
            await this.load();
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("The watch could not be added.");
        }
    }

    async stop(watch) {
        await this.orm.call("jakh.assistant.watch", "stop", [[watch.id]]);
        await this.load();
    }

    describe(params) {
        return Object.entries(params || {}).filter(([, value]) => value !== false && value !== null)
            .map(([key, value]) => `${key}: ${value}`).join(", ");
    }
}

registry.category("actions").add("jakh_assistant.watches", JakhWatches);
