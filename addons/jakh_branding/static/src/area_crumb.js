/** @odoo-module **/
/**
 * Getting around (R45, 18 November 2026): the first breadcrumb is the area the screen belongs to ("Finance &
 * Accounting › Invoices"); it opens the area's own page. Native menus only: no action, menu or access is added.
 * A patch of the native breadcrumbs (not a sub-component), so screens with their own breadcrumbs (CRM's) get it too.
 */

import { useBus, useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { render } from "@web/owl2/utils";
import { Breadcrumbs } from "@web/search/breadcrumbs/breadcrumbs";

/** The area to show before the crumbs: the current area, when it has a page and is not the screen on show. */
export function areaCrumbFor(area, action, isSmall) {
    if (!area?.actionID || isSmall) {
        return null;
    }
    if (action?.tag === "jakh_home" || action?.tag === "jakh_area" || (action?.id && action.id === area.actionID)) {
        return null;
    }
    return area;
}

patch(Breadcrumbs.prototype, {
    setup() {
        super.setup(...arguments);
        this.jakhMenu = useService("menu");
        this.jakhAction = useService("action");
        useBus(this.env.bus, "MENUS:APP-CHANGED", () => render(this));
    },

    get jakhArea() {
        return areaCrumbFor(this.jakhMenu.getCurrentApp?.(), this.jakhAction.currentController?.action, this.uiService?.isSmall);
    },

    jakhOpenArea(ev) {
        ev.preventDefault();
        const area = this.jakhArea;
        if (area) {
            return this.jakhMenu.selectMenu(area);
        }
    },
});
