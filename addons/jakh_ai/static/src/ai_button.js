/** @odoo-module **/

import { Component, onMounted, proxy } from "@odoo/owl";
import { isMacOS } from "@web/core/browser/feature_detection";
import { useHotkey } from "@web/core/hotkeys/hotkey_hook";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

import { aiEvents, loadUiState } from "./ai_context";

export const AI_HOTKEY = "alt+shift+a";

/** The keys people press: the engine maps "alt" to the Control key on a Mac. */
export function hotkeyLabels(mac = isMacOS()) {
    return mac ? { text: "Ctrl+Shift+A", aria: "Control+Shift+A" } : { text: "Alt+Shift+A", aria: "Alt+Shift+A" };
}

/** The AI review button beside the language switch, on every screen. Hidden when AI review is off
 * for this person; in checks-only mode it still opens the panel (JAKH's checks, no data sent). */
export class JakhAiButton extends Component {
    static template = "jakh_ai.Button";

    setup() {
        this.orm = useService("orm").silent;
        this.state = proxy({ mode: "off", loaded: false });
        this.label = _t("AI review");
        this.keys = hotkeyLabels();
        this.hint = _t("AI review: a summary of this screen and what needs attention (%(keys)s)", { keys: this.keys.text });
        // An optional toolbar request must not delay mounting the web client.
        onMounted(async () => {
            const ui = await loadUiState(this.orm);
            this.state.mode = ui.mode || "off";
            this.state.loaded = true;
        });
        useHotkey(AI_HOTKEY, () => this.open(), { global: true });
    }

    get visible() {
        return this.state.loaded && this.state.mode !== "off";
    }

    open() {
        if (this.visible) {
            aiEvents.dispatchEvent(new CustomEvent("jakh-ai:open"));
        }
    }
}

registry.category("systray").add("jakh_ai.button", { Component: JakhAiButton }, { sequence: 4 });
