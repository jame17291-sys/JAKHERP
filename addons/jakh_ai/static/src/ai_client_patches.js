/** @odoo-module **/

import { JakhApprovals } from "@jakh_core/approvals";
import { JakhDashboard } from "@jakh_core/dashboard";
import { JakhArea, JakhHome } from "@jakh_core/home";
import { patch } from "@web/core/utils/patch";
import { ProjectWorkspace } from "@jakh_operations/project_workspace";

import { clientScreen, useJakhAiScreen } from "./ai_context";
import { projectWorkspaceScreen } from "./ai_context";

// Use the existing permission-filtered project-record collector and consent flow.
// No computed browser figures, arbitrary model or external documents are sent.
patch(ProjectWorkspace.prototype, {
    setup() {
        super.setup(...arguments);
        useJakhAiScreen(this, () => projectWorkspaceScreen(this.projectId));
    },
});

/** JAKH client actions publish their tag and the state the server needs to read the same data
 * (the dashboard's period). Any other client action is reviewed by its tag alone (help). */
patch(JakhDashboard.prototype, {
    setup() {
        super.setup(...arguments);
        useJakhAiScreen(this, () => clientScreen("jakh_dashboard", { period: this.state.period }, this.env.config?.getDisplayName?.() || ""));
    },
});

patch(JakhApprovals.prototype, {
    setup() {
        super.setup(...arguments);
        useJakhAiScreen(this, () => clientScreen("jakh_approvals", {}, this.env.config?.getDisplayName?.() || ""));
    },
});

for (const [Action, tag] of [[JakhHome, "jakh_home"], [JakhArea, "jakh_area"]]) {
    patch(Action.prototype, {
        setup() {
            super.setup(...arguments);
            useJakhAiScreen(this, () => clientScreen(tag, { period: "month" }, this.env.config?.getDisplayName?.() || ""));
        },
    });
}
