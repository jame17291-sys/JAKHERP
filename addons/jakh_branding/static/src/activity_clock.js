/** @odoo-module **/

import { Store } from "@mail/core/common/store_service";
import { ActivityMenu } from "@mail/core/web/activity_menu";
import { user } from "@web/core/user";
import { patch } from "@web/core/utils/patch";

/**
 * The activity clock reads every screen (R44, jakh_branding/models/activity_clock.py): my activities first (the
 * badge still counts my late and today ones), then the others' activities on records I may read, both in every
 * company I have. A count opens the activity list of that screen and timing, with the assignee shown; the
 * screen's name still opens the screen itself. The web client shows the companies selected in the switcher
 * only, so opening the clock's figures adds the user's other companies to that selection (the current company
 * stays first; never a company the user does not have).
 */
export const TIMING_FILTERS = {
    overdue: "activities_overdue",
    today: "activities_today",
    upcoming_all: "activities_upcoming_all",
};

/** The activity list for one screen of the clock ("mine" or "others") and timing (all when none). */
export function clockAction({ part, group, timing, clock, userId }) {
    const domain =
        part === "mine"
            ? [["id", "in", [...(group.activity_ids || [])]]]
            : [["res_model", "=", group.model], "|", ["user_id", "=", false], ["user_id", "!=", userId]];
    const context = { force_search_count: 1 };
    if (TIMING_FILTERS[timing]) {
        context[`search_default_${TIMING_FILTERS[timing]}`] = 1;
    }
    const views = clock?.views || {};
    return {
        type: "ir.actions.act_window",
        name: group.name,
        res_model: "mail.activity",
        domain,
        context,
        views: [
            [views.list || false, "list"],
            [views.kanban || false, "kanban"],
            [false, "form"],
        ],
        search_view_id: [views.search || false],
    };
}

/** The companies to select so that the clock's figures show: null when they already are. */
export function companiesToOpen(clockCompanyIds, activeIds, allowedIds) {
    const missing = (clockCompanyIds || []).filter((id) => allowedIds.includes(id) && !activeIds.includes(id));
    return missing.length ? [...activeIds, ...missing] : null;
}

patch(Store.prototype, {
    setup() {
        super.setup(...arguments);
        /** @type {{groups: Object[], overdue_count: number, company_ids: number[], views: Object}|undefined} */
        this.jakh_activity_clock = undefined;
    },
});

patch(ActivityMenu.prototype, {
    get jakhOthers() {
        return this.store.jakh_activity_clock?.groups || [];
    },
    /** A red marker on the clock: others have late activities I can see (never added to the badge). */
    get jakhOthersLate() {
        return (this.store.jakh_activity_clock?.overdue_count || 0) > 0;
    },
    async jakhSelectCompanies() {
        const companyIds = companiesToOpen(
            this.store.jakh_activity_clock?.company_ids,
            user.activeCompanies.map((company) => company.id),
            user.allowedCompanies.map((company) => company.id)
        );
        if (companyIds) {
            await user.activateCompanies(companyIds, { includeChildCompanies: false, reload: false });
        }
    },
    async openActivityGroup(group, filter = "all", newWindow) {
        // A count of mine opens exactly the activities it counts, on any screen and in every company I have
        // (the engine filtered the screen's own list, and JAKH screens have no activity filters).
        if (group.type === "activity" && group.model !== "mail.activity" && TIMING_FILTERS[filter]) {
            this.dropdown.close();
            await this.jakhSelectCompanies();
            return this.action.doAction(
                clockAction({ part: "mine", group, timing: filter, clock: this.store.jakh_activity_clock, userId: this.userId }),
                { newWindow, clearBreadcrumbs: true }
            );
        }
        return super.openActivityGroup(group, filter, newWindow);
    },
    async executeActivityAction(group, domain, views, context, newWindow) {
        await this.jakhSelectCompanies();
        return super.executeActivityAction(group, domain, views, context, newWindow);
    },
    async openOthersActivities(group, timing, newWindow) {
        this.dropdown.close();
        await this.jakhSelectCompanies();
        return this.action.doAction(
            clockAction({ part: "others", group, timing, clock: this.store.jakh_activity_clock, userId: this.userId }),
            { newWindow, clearBreadcrumbs: true }
        );
    },
});
