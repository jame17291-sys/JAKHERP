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
        this.orm = useService("orm");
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
        if (record.isDirty) await record.save();
        const action = await this.orm.call(record.resModel, "action_jakh_journey", [[record.resId], step.key]);
        if (action) await this.action.doAction(action);
    }
}

registry.category("fields").add("jakh_journey", { component: JakhJourney, supportedTypes: ["json"] });
