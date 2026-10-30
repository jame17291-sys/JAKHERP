/** @odoo-module **/

import { Component } from "@odoo/owl";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { STATIC_ACTIONS_GROUP_NUMBER } from "@web/search/action_menus/action_menus";

/** Which models Studio supports, loaded once for Settings administrators only. */
export const jakhStudioService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        const models = { forms: new Set(), reports: new Set() };
        if (user.isSystem) {
            orm.silent.call("jakh.designer.design", "studio_models", []).then((result) => {
                result.forms.forEach((model) => models.forms.add(model));
                result.reports.forEach((model) => models.reports.add(model));
            }).catch(() => {});
        }
        return models;
    },
};
registry.category("services").add("jakh_studio", jakhStudioService);

/** Studio shortcuts in the gear menu: change this form, or build a report from this list. */
export class JakhStudioEntry extends Component {
    static template = "jakh_designer.StudioEntry";
    static components = { DropdownItem };
    setup() {
        this.action = useService("action");
    }
    get isForm() {
        return this.env.config.viewType === "form";
    }
    open() {
        const target = this.isForm ? "jakh_designer.action_designer" : "jakh_designer.action_report_builder";
        return this.action.doAction(target, { additionalContext: { jakh_designer_model: this.env.searchModel.resModel } });
    }
}

registry.category("cogMenu").add("jakh-studio", {
    Component: JakhStudioEntry,
    groupNumber: STATIC_ACTIONS_GROUP_NUMBER,
    isDisplayed: ({ config, searchModel }) => {
        const studio = useService("jakh_studio");
        if (!user.isSystem || config.actionType !== "ir.actions.act_window") return false;
        if (config.viewType === "form") return studio.forms.has(searchModel.resModel);
        return ["list", "kanban", "pivot", "graph"].includes(config.viewType) && studio.reports.has(searchModel.resModel);
    },
}, { sequence: 40 });
