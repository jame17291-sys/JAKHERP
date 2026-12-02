/** @odoo-module **/

import { Component, proxy, usePlugin } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { ORM } from "@web/core/orm_plugin";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { clearUncommittedChanges } from "@web/webclient/actions/action_plugin";
import { session } from "@web/session";

/** A personal preference, using native permissions and the native form guard. */
export class JakhLanguageSwitch extends Component {
    static template = "jakh_branding.LanguageSwitch";

    setup() {
        this.orm = usePlugin(ORM);
        const codes = session.jakh_language_codes || [];
        this.isArabic = user.context.lang?.startsWith("ar");
        const targetCode = this.isArabic
            ? (codes.includes("en_US") ? "en_US" : null)
            : (codes.includes("ar_001") ? "ar_001" : codes.find((code) => code.startsWith("ar_")) || null);
        this.state = proxy({ busy: false, targetCode });
    }

    async switchLanguage() {
        if (this.state.busy || !this.state.targetCode) return;
        this.state.busy = true;
        try {
            // Save/discard/validation follow the same path as native navigation.
            if (!(await clearUncommittedChanges(this.env.bus))) return;
            await this.orm.write("res.users", [user.userId], { lang: this.state.targetCode });
            // Honor the saved preference by clearing legacy URL locale overrides.
            // Leave the current action, record, company and other parameters intact.
            const destination = new URL(browser.location.href);
            if (destination.searchParams.has("lang") || destination.searchParams.has("jakh_lang")) {
                destination.searchParams.delete("lang");
                destination.searchParams.delete("jakh_lang");
                browser.history.replaceState(browser.history.state, "", destination.href);
            }
            browser.location.reload();
        } finally {
            this.state.busy = false;
        }
    }
}

registry.category("systray").add("jakh_branding.language_switch", {
    Component: JakhLanguageSwitch,
}, { sequence: 2 });
