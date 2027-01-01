/** @odoo-module **/
import { browser } from "@web/core/browser/browser";
import { patch } from "@web/core/utils/patch";
import { JakhWorkshopScreen } from "@jakh_manufacturing/screen";

patch(JakhWorkshopScreen.prototype, {
    /** The server records who took the files before it gives their address. */
    async takeMachineFiles() {
        const url = await this.ask(() => this.call("take_machine_files", [this.state.work.id]));
        if (url) { browser.location.assign(url); }
    },
});
