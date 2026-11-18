/** @odoo-module **/

/**
 * Replace vendor promotions in customer-facing presentation, not business
 * records, framework namespaces, validation messages, or license notices.
 */
import { patch } from "@web/core/utils/patch";
import { SettingsApp } from "@web/webclient/settings_form_view/settings/settings_app";
import { SettingsPage } from "@web/webclient/settings_form_view/settings/settings_page";

const SETTINGS_ICONS = Object.freeze({
    base: "settings",
    general_settings: "settings",
    crm: "handshake",
    sale: "assignment",
    sale_management: "assignment",
    account: "account_balance",
    purchase: "shopping_cart",
    stock: "inventory_2",
    project: "assignment",
    calendar: "calendar_today",
    mail: "mail",
    jakh_core: "construction",
    jakh_assurance: "fact_check",
});

export function jakhSettingsIcon(key) {
    return SETTINGS_ICONS[key] || "settings";
}

/**
 * A settings menu opens on the app its action names (Expenses, Timesheets ...). When the
 * user's groups hide that app's block (an administrator who is not an expense or timesheet
 * manager), the native page has no tab with that key and failed to draw its side panel.
 * Open the first app the user can see instead.
 */
export function jakhSettingsTab(modules, selectedTab) {
    if (!modules?.length || modules.some((module) => module.key === selectedTab)) {
        return selectedTab;
    }
    return modules[0].key;
}

patch(SettingsPage.prototype, {
    setup() {
        super.setup(...arguments);
        this.state.selectedTab = jakhSettingsTab(this.props.modules, this.state.selectedTab);
    },
    jakhSettingsIcon(key) {
        return jakhSettingsIcon(key);
    },
});

patch(SettingsApp.prototype, {
    get jakhSettingsIcon() {
        return jakhSettingsIcon(this.props.key);
    },
});
