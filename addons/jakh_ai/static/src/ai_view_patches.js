/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { CalendarController } from "@web/views/calendar/calendar_controller";
import { FormController } from "@web/views/form/form_controller";
import { KanbanController } from "@web/views/kanban/kanban_controller";
import { ListController } from "@web/views/list/list_controller";

import { useJakhAiScreen, windowScreen } from "./ai_context";

/** Every view type's controller publishes its screen for the AI review button (view type ->
 * controller). Graph, pivot, activity and hierarchy load later, in web.assets_backend_lazy:
 * ai_view_patches_lazy.js patches them there. tests/test_ai_frontend.mjs fails when an installed
 * view type is missing from both files. */
export const AI_VIEW_CONTROLLERS = {
    form: FormController,
    list: ListController,
    kanban: KanbanController,
    calendar: CalendarController,
};

export function patchController(Controller) {
    patch(Controller.prototype, {
        setup() {
            super.setup(...arguments);
            useJakhAiScreen(this, () => windowScreen(this));
        },
    });
}

for (const Controller of new Set(Object.values(AI_VIEW_CONTROLLERS))) {
    patchController(Controller);
}
