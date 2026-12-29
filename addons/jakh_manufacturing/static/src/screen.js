/** @odoo-module **/
import { Component, markup, onMounted, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { scanBarcode } from "@web/core/barcode/barcode_dialog";
import { isBarcodeScannerSupported } from "@web/core/barcode/barcode_video_scanner";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const PLACE = "jakh_workshop_centre";
const MODEL = "jakh.workshop.screen";

/** The workshop screen: one work centre, large buttons, and one operation at a time. Each button runs the operation's own
 * step on the server, so every check of the ERP still applies. */
export class JakhWorkshopScreen extends Component {
    static template = "jakh_manufacturing.WorkshopScreen";
    props = useProps(standardActionServiceProps);
    state = proxy({
        loading: true, busy: false, error: "", message: "", code: "",
        data: { centres: [], centre: false, stopped: false, reasons: [], work: [] },
        work: false, tool: 0, answers: {}, cause: "", note: "", correction: "", stopping: false, reason: 0, stopNote: "", hours: 1,
    });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.camera = isBarcodeScannerSupported();
        const context = this.props.action?.context || {};
        this.start = { centre: context.default_centre_id || Number(browser.localStorage.getItem(PLACE)) || false, work: context.default_work_id || false };
        onMounted(async () => {
            await this.load(this.start.centre);
            if (this.start.work) { await this.choose(this.start.work); }
            this.timer = browser.setInterval(() => this.quietly(), 60000);
        });
        onWillUnmount(() => browser.clearInterval(this.timer));
    }

    /** One request at a time; its error stays on the screen until the next step. */
    async ask(work) {
        if (this.state.busy) { return false; }
        this.state.busy = true;
        this.state.error = "";
        this.state.message = "";
        try {
            return await work();
        } catch (error) {
            this.state.error = error.data?.message || error.message || _t("This step could not be recorded.");
            return false;
        } finally {
            this.state.busy = false;
            this.state.loading = false;
        }
    }

    call(method, args) { return this.orm.call(MODEL, method, args); }

    show(data) {
        this.state.data = data;
        if (data.centre) { browser.localStorage.setItem(PLACE, String(data.centre.id)); }
    }

    async load(centre) {
        const data = await this.ask(() => this.call("get_work", [centre || false]));
        if (data) { this.show(data); }
    }

    /** The list follows the workshop. It never touches an operation that somebody is filling in. */
    async quietly() {
        if (this.state.busy || this.state.work || this.state.stopping || !this.state.data.centre) { return; }
        try {
            const data = await this.orm.silent.call(MODEL, "get_work", [this.state.data.centre.id]);
            if (!this.state.busy && !this.state.work) { this.show(data); }
        } catch { /* The next step reports a lost connection. */ }
    }

    changeCentre(ev) {
        this.close();
        return this.load(Number(ev.target.value));
    }

    async choose(id) {
        const work = await this.ask(() => this.call("get_details", [id]));
        if (work) { this.open(work); }
    }

    open(work) {
        this.state.work = work;
        this.state.tool = work.tool ? work.tool.id : 0;
        this.state.cause = "";
        this.state.note = "";
        this.state.correction = "";
        this.state.answers = Object.fromEntries((work.check.lines || []).map((line) => [String(line.id), {
            value: line.kind === "yes_no" ? line.answer : line.kind === "record" ? line.text : line.value, gauge: line.gauge }]));
    }

    close() { this.state.work = false; this.state.stopping = false; }

    async step(step) {
        const id = this.state.work.id;
        const data = await this.ask(() => this.call("run_step", [id, step, this.state.tool || false]));
        if (!data) { return; }
        this.show(data);
        if (step === "finish") {
            this.close();
            this.state.message = _t("The operation is finished.");
        } else {
            await this.choose(id);
        }
    }

    get checkBlocks() { return ["waiting", "failed"].includes(this.state.work.check.state); }
    get stateLabel() { return { progress: _t("Running"), ready: _t("Ready"), blocked: _t("Waiting for earlier work") }; }
    checkLabel(check) {
        return { waiting: _t("This operation needs its quality check before you finish."), failed: _t("The last check failed. Correct the work, then check again."),
            passed: _t("The quality check is passed.") }[check.state] || "";
    }
    minutes(work) { return _t("%(done)s of %(planned)s minutes", { done: work.minutes, planned: work.expected }); }
    picture(plan) { return markup(plan.drawing); }  // Built by the server from numbers and escaped marks.

    setAnswer(line, value) { this.state.answers[String(line.id)].value = value; }
    chooseTool(ev) {
        this.state.tool = Number(ev.target.value);
    }

    setGauge(line, value) { this.state.answers[String(line.id)].gauge = Number(value); }

    async saveCheck(verdict) {
        const values = { cause: this.state.cause, note: this.state.note, correction: this.state.correction };
        const work = await this.ask(() => this.call("save_check", [this.state.work.check.id, this.state.answers, verdict, values]));
        if (work) {
            this.open(work);
            this.state.message = verdict === "pass" && work.check.state === "passed" ? _t("The check is passed.") : _t("The result is recorded.");
        }
    }

    openCheck() {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "jakh.quality.check", res_id: this.state.work.check.id,
            views: [[false, "form"]], target: "current" });
    }

    async confirmCut(plan) {
        const work = await this.ask(() => this.call("confirm_cut", [plan.id, this.state.work.id]));
        if (work) { this.open(work); this.state.message = _t("The cutting plan is recorded as done."); }
    }

    async reportStop() {
        const data = await this.ask(() => this.call("report_stop", [this.state.data.centre.id, Number(this.state.reason), this.state.stopNote, this.state.hours]));
        if (data) { this.show(data); this.close(); this.state.stopNote = ""; this.state.message = _t("The stoppage is reported."); }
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
        const found = await this.ask(() => this.call("read_label", [code]));
        if (!found) { return; }
        if (found.tool) {
            if (this.state.work && this.state.work.tools.some((tool) => tool.id === found.tool)) {
                this.state.tool = found.tool;
                this.state.message = _t("%s is chosen.", found.name);
            } else {
                this.state.error = _t("Open an operation that uses %s first.", found.name);
            }
            return;
        }
        this.close();
        await this.load(found.centre);
        if (found.work) { await this.choose(found.work); }
    }
}

registry.category("actions").add("jakh_workshop_screen", JakhWorkshopScreen);
