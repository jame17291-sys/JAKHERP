/** @odoo-module **/

import { ActivityController } from "@mail/views/web/activity/activity_controller";
import { GraphController } from "@web/views/graph/graph_controller";
import { PivotController } from "@web/views/pivot/pivot_controller";
import { HierarchyController } from "@web_hierarchy/hierarchy_controller";

import { patchController } from "./ai_view_patches";

/** The view types the engine loads on first use (web.assets_backend_lazy). */
export const AI_LAZY_VIEW_CONTROLLERS = {
    graph: GraphController,
    pivot: PivotController,
    activity: ActivityController,
    hierarchy: HierarchyController,
};

for (const Controller of new Set(Object.values(AI_LAZY_VIEW_CONTROLLERS))) {
    patchController(Controller);
}
