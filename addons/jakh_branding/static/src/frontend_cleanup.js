/** @odoo-module **/

/**
 * Replace vendor promotions in customer-facing presentation, not business
 * records, framework namespaces, validation messages, or license notices.
 */
import { evaluateBooleanExpr } from "@web/core/py_js/py";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { SettingsFormCompiler } from "@web/webclient/settings_form_view/settings_form_compiler";
import { SettingsApp } from "@web/webclient/settings_form_view/settings/settings_app";
import { SettingsPage } from "@web/webclient/settings_form_view/settings/settings_page";
import { DEFAULT_ICON, glyphFor } from "@jakh_branding/app_icons";

// Settings tabs that are not an app of their own. Every app tab uses its JAKH app icon, the set the
// home screen and menus use (app_icons.js), so a settings tab looks like the app it configures (R44).
const SETTINGS_ICONS = Object.freeze({
    base: "settings",
    general_settings: "settings",
    jakh_core: "construction",
});

export function jakhSettingsIcon(key) {
    if (SETTINGS_ICONS[key]) {
        return SETTINGS_ICONS[key];
    }
    const glyph = key ? glyphFor(key) : DEFAULT_ICON;
    return glyph === DEFAULT_ICON ? "settings" : glyph;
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

/**
 * When a settings app, wrapper or block shows nothing (owner, 18 November 2026: "there is nothing
 * displayed in the maintenance setting?"). Returns a condition in the language of the native
 * `invisible` attributes, read on the same settings record: "True" never shows anything, "False"
 * always shows something. A block is empty when each of its children is hidden: after JAKH removes an
 * add-on offer (`invisible="not module_..."`) or the server drops a node of a group the viewer lacks.
 * An app (or a wrapper div holding blocks) is empty when each of its children is. Any other node, a
 * setting, a widget, a note, counts as content unless its own `invisible` hides it. Generic: no
 * module or setting is named here.
 */
export function jakhSettingsHiddenExpr(node) {
    const own = (element) => {
        const value = (element.getAttribute("invisible") || "").trim();
        if (!value || value === "0" || value === "False" || value === "false") {
            return "False";
        }
        return value === "1" || value === "True" || value === "true" ? "True" : value;
    };
    const either = (conditions) => {
        if (conditions.includes("True")) {
            return "True";
        }
        const open = conditions.filter((condition) => condition !== "False");
        return open.length ? open.map((condition) => `(${condition})`).join(" or ") : "False";
    };
    const each = (conditions) => {
        if (conditions.includes("False")) {
            return "False";
        }
        const open = conditions.filter((condition) => condition !== "True");
        return open.length ? open.map((condition) => `(${condition})`).join(" and ") : "True";
    };
    const tag = (element) => (element.tagName || "").toLowerCase();
    const hidden = (element) => {
        const children = [...element.children];
        const container =
            tag(element) === "app" ||
            tag(element) === "block" ||
            (tag(element) === "div" && children.some((child) => tag(child) === "block"));
        if (!container) {
            return own(element);
        }
        return either([own(element), each(children.map(hidden))]);
    };
    return hidden(node);
}

/** The apps listed in the settings side panel: an app with nothing to show for this viewer is left out. */
export function jakhVisibleSettingsModules(modules, isHidden) {
    return (modules || []).filter((module) => {
        if (!module.jakhHidden || module.jakhHidden === "False") {
            return true;
        }
        try {
            return !isHidden(module.jakhHidden);
        } catch {
            // Never hide an app because a condition could not be read: show it as the native page would.
            return true;
        }
    });
}

patch(SettingsFormCompiler.prototype, {
    compileApp(el, params) {
        const compiled = super.compileApp(...arguments);
        const module = params.modules.at(-1);
        if (compiled && module?.key === el.getAttribute("name")) {
            module.jakhHidden = jakhSettingsHiddenExpr(el);
        }
        return compiled;
    },
    compileBlock(el, params) {
        // No block title without a setting under it. The block's own `invisible` is applied by the
        // native compiler on top of this.
        return this.applyInvisible(jakhSettingsHiddenExpr(el), super.compileBlock(...arguments), params);
    },
});

patch(SettingsPage.prototype, {
    setup() {
        super.setup(...arguments);
        this.state.selectedTab = jakhSettingsTab(this.jakhVisibleModules(), this.state.selectedTab);
    },
    jakhVisibleModules(modules = this.props.modules) {
        const record = this.env.model?.root;
        return jakhVisibleSettingsModules(modules, (condition) =>
            evaluateBooleanExpr(condition, record?.evalContextWithVirtualIds)
        );
    },
    jakhShowsModule(module) {
        return this.jakhVisibleModules([module]).length > 0;
    },
    jakhSettingsIcon(key) {
        return jakhSettingsIcon(key);
    },
    get jakhSettingsLead() {
        const module = this.selectedModule();
        if (module?.key === "general_settings") {
            return _t("Your company, users, languages, email and the options every app shares. Changes take effect when you save.");
        }
        return _t("Choose how %(app)s works for your company. Changes take effect when you save.", {
            app: module?.string || "",
        });
    },
});

patch(SettingsApp.prototype, {
    get jakhSettingsIcon() {
        return jakhSettingsIcon(this.props.key);
    },
});
