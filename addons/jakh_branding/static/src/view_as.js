/** @odoo-module **/

import { Component, proxy, usePlugin } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { rpc } from "@web/core/network/rpc";
import { ORM } from "@web/core/orm_plugin";
import { registry } from "@web/core/registry";
import { session } from "@web/session";
import { clearUncommittedChanges } from "@web/webclient/actions/action_plugin";

/** Administrators on demonstration databases switch into a designation's demo user and back. */
export class JakhViewAs extends Component {
    static template = "jakh_branding.ViewAs";
    static components = { Dropdown, DropdownItem };

    setup() {
        this.orm = usePlugin(ORM);
        this.info = session.jakh_view_as || {};
        this.state = proxy({ busy: false, presets: null });
    }

    async loadPresets() {
        if (this.state.presets) return;
        const options = await this.orm.call("jakh.view.as", "get_options", []);
        this.state.presets = options.presets;
    }

    async go(route, params = {}) {
        if (this.state.busy) return;
        this.state.busy = true;
        try {
            if (!(await clearUncommittedChanges(this.env.bus))) return;
            const result = await rpc(route, params);
            // A fresh page loads the other account's menus, rights and dashboard
            // (a portal persona lands on its portal page).
            browser.location.assign(result?.redirect || "/odoo");
        } finally {
            this.state.busy = false;
        }
    }

    start(preset) { return this.go("/jakh/view_as/start", { code: preset.code }); }

    back() { return this.go("/jakh/view_as/return"); }
}

registry.category("systray").add("jakh_branding.view_as", {
    Component: JakhViewAs,
    isDisplayed: () => Boolean(session.jakh_view_as?.active || session.jakh_view_as?.enabled),
}, { sequence: 3 });
