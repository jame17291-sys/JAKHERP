/** Only dashboard administrators see the Share button on dashboards (31 October 2026). */
import { onWillStart } from "@odoo/owl";
import { SpreadsheetDashboardAction } from "@spreadsheet_dashboard/bundle/dashboard_action/dashboard_action";
import { user } from "@web/core/user";
import { patch } from "@web/core/utils/patch";

patch(SpreadsheetDashboardAction.prototype, {
    setup() {
        super.setup();
        this.jakhCanShare = false;
        onWillStart(async () => {
            this.jakhCanShare = await user.hasGroup("spreadsheet_dashboard.group_dashboard_manager");
        });
    },
});
