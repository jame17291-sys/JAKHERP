/** @odoo-module **/
import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { _t } from "@web/core/l10n/translation";

export function filterDatasets(entries, query, mode, area) {
    const text = String(query || "").toLocaleLowerCase().trim();
    return entries.filter(row => (!mode || row.mode === mode) && (!area || row.area === area) &&
        (!text || [row.title, row.detail, row.area].join(" ").toLocaleLowerCase().includes(text)));
}

export class DataCentre extends Component {
    static template = "jakh_core.DataCentre";
    props = useProps(standardActionServiceProps);
    state = proxy({ entries: [], query: "", mode: "ready", area: "", loading: true, busy: false, error: "", company: "", rules: "" });
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onMounted(() => { void this.load(); });
    }
    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const result = await this.orm.call("jakh.data.centre", "catalogue", []);
            Object.assign(this.state, { entries: result.entries, company: result.company, rules: result.rules });
        } catch {
            this.state.error = _t("The data library could not be loaded. Please try again.");
        } finally { this.state.loading = false; }
    }
    get tabs() {
        return [["ready", _t("Excel templates")], ["specialist", _t("Specialist imports")],
            ["guided", _t("Guided entry")], ["workflow", _t("Generated and controlled records")]].map(([key, title]) =>
            ({ key, title, count: this.state.entries.filter(row => row.mode === key).length }));
    }
    get areas() { return [...new Set(this.state.entries.filter(r => r.mode === this.state.mode).map(r => r.area))].sort(); }
    get rows() { return filterDatasets(this.state.entries, this.state.query, this.state.mode, this.state.area); }
    choose(mode) { this.state.mode = mode; this.state.area = ""; }
    async open(row) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.error = "";
        try {
            const result = await this.orm.call("jakh.data.centre", "open_entry", [row.key, row.engine]);
            await this.action.doAction(result);
        } catch {
            this.state.error = _t("This dataset could not be opened. Your access may have changed; refresh the library.");
        } finally { this.state.busy = false; }
    }
    history() { return this.action.doAction("jakh_core.action_data_import_jobs"); }
}
registry.category("actions").add("jakh_data_centre", DataCentre);
