/** @odoo-module **/

import { Component, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/** A journey bar: the stages of a tender or project in order, each with its status. Clicking a
 * stage asks the record for the screen to open (``action_jakh_journey``). */
export class JakhJourney extends Component {
    static template = "jakh_core.Journey";
    props = useProps(standardFieldProps);

    setup() {
        this.action = useService("action");
    }

    get steps() {
        return this.props.record.data[this.props.name] || [];
    }

    stateLabel(step) {
        return { done: _t("Done"), current: _t("Next step"), todo: _t("Later") }[step.state] || "";
    }

    async open(step) {
        const record = this.props.record;
        if (!record.resId) return;
        if (record.isDirty && !(await record.save())) return;
        // Native object buttons run clean_action on the server. A plain ORM
        // call skips that processing, leaving view_mode-only actions without
        // the views array required by the action manager.
        await this.action.doActionButton({
            type: "object",
            name: "action_jakh_journey",
            resModel: record.resModel,
            resId: record.resId,
            resIds: [record.resId],
            context: { ...record.context },
            args: JSON.stringify([step.key]),
        });
    }
}

registry.category("fields").add("jakh_journey", { component: JakhJourney, supportedTypes: ["json"] });
