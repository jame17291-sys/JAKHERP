/** @odoo-module **/

import { ActivityMenu } from "@mail/core/web/activity_menu";
import { patch } from "@web/core/utils/patch";

/** A group of reminders opens the reminders it counts. Odoo opens it on "Late" and "Today"; a group whose reminders are all
 * due later opened an empty list (January 2027), although the clock beside it showed one. */
patch(ActivityMenu.prototype, {
    openActivityGroup(group, filter = "all", newWindow) {
        if (filter === "all" && !group.overdue_count && !group.today_count) {
            filter = "upcoming_all";
        }
        return super.openActivityGroup(group, filter, newWindow);
    },
});
