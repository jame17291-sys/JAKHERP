/** @odoo-module **/
import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { scanBarcode } from "@web/core/barcode/barcode_dialog";
import { isBarcodeScannerSupported } from "@web/core/barcode/barcode_video_scanner";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "jakh.steel.screen";

/** Scan steel pieces: a finished workshop step, onto a truck, in at the site, or erected. Every scan is the piece's own step on the
 * server, with all its checks. */
export class JakhSteelScan extends Component {
    static template = "jakh_steel.Scan";
    props = useProps(standardActionServiceProps);
    state = proxy({ loading: true, busy: false, error: "", message: "", code: "", modes: [], steps: [], loads: [], mode: "", step: "", load: false,
        loadId: 0, damaged: false, note: "", done: [] });

    setup() {
        this.orm = useService("orm");
        this.camera = isBarcodeScannerSupported();
        const context = this.props.action?.context || {};
        this.first = { mode: context.default_mode || "", load: context.default_load_id || false };
        onMounted(() => this.begin());
    }

    async ask(work) {
        if (this.state.busy) { return false; }
        Object.assign(this.state, { busy: true, error: "", message: "" });
        try {
            return await work();
        } catch (error) {
            this.state.error = error.data?.message || error.message || _t("This step could not be recorded.");
            return false;
        } finally {
            Object.assign(this.state, { busy: false, loading: false });
        }
    }

    call(method, args) { return this.orm.call(MODEL, method, args); }

    async begin() {
        const start = await this.ask(() => this.call("get_start", [this.first.load]));
        if (!start) { return; }
        Object.assign(this.state, { modes: start.modes, steps: start.steps, loads: start.loads });
        this.choose(start.modes.includes(this.first.mode) ? this.first.mode : start.modes[0] || "");
        if (this.first.load) { await this.pick(this.first.load); }
    }

    get modeNames() {
        return { work: _t("Workshop step"), out: _t("Load a truck"), in: _t("Receive at the site"), up: _t("Erected") };
    }
    get openLoads() {
        const states = this.state.mode === "in" ? ["left", "arrived"] : ["draft", "loading"];
        return this.state.loads.filter((load) => states.includes(load.state));
    }
    get needsLoad() { return ["out", "in"].includes(this.state.mode); }
    get ready() { return this.state.mode === "work" ? Boolean(this.state.step) : !this.needsLoad || Boolean(this.state.load); }
    get waiting() { return (this.state.load?.lines || []).filter((line) => this.state.mode === "in" ? !line.received : !line.loaded); }
    weight(load) {
        return load.limit ? _t("%(loaded)s of %(limit)s kg", { loaded: load.kg, limit: load.limit }) : _t("%s kg", load.kg);
    }

    choose(mode) {
        Object.assign(this.state, { mode, load: false, loadId: 0, damaged: false, note: "", error: "", message: "" });
    }

    async pick(id) {
        this.state.loadId = Number(id);
        this.state.load = Number(id) ? await this.ask(() => this.call("get_load", [Number(id)])) : false;
    }

    async scan() {
        let code = "";
        try { code = await scanBarcode(this.env); } catch (error) { this.state.error = error.message; }
        if (code) { await this.read(code); }
    }

    onCode(ev) {
        if (ev.key !== "Enter") { return; }
        ev.preventDefault();
        const code = this.state.code.trim();
        this.state.code = "";
        if (code) { return this.read(code); }
    }

    async read(code) {
        const { mode, step, loadId, damaged, note } = this.state;
        const found = await this.ask(() => this.call("scan", [mode, code, step || false, loadId || false, damaged ? "damaged" : "good", note]));
        if (!found) { return; }
        if (!found.piece) {
            this.choose(found.mode);
            Object.assign(this.state, { load: found.load, loadId: found.load.id });
            if (!this.state.loads.some((load) => load.id === found.load.id)) { this.state.loads.push({ id: found.load.id, name: found.load.name, state: found.load.state }); }
            return;
        }
        if (found.load) { this.follow(found.load); }
        Object.assign(this.state, { damaged: false, note: "", message: _t("%(piece)s: %(stage)s", { piece: found.piece.name, stage: found.piece.stage }) });
        this.state.done.unshift({ ...found.piece, key: this.state.done.length + 1 });
        this.state.done.splice(30);
    }

    follow(load) {
        this.state.load = load;
        const row = this.state.loads.find((item) => item.id === load.id);
        if (row) { row.state = load.state; }
    }

    async takeOff(line) {
        const load = await this.ask(() => this.call("take_off", [this.state.load.id, line.id]));
        if (load) { this.follow(load); this.state.message = _t("%s is off the list.", line.name); }
    }

    async finish(step) {
        const load = await this.ask(() => this.call("load_step", [this.state.load.id, step]));
        if (!load) { return; }
        this.follow(load);
        this.state.message = step === "leave" ? _t("The truck has left.") : _t("The truck is received.");
    }
}

registry.category("actions").add("jakh_steel_scan", JakhSteelScan);
