/** @odoo-module **/

import { Component, onWillStart, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

import { safeUrl } from "./ask_panel";

/** Jobs (JA-38, JA-63, JA-64, JA-65): the Jobs page, "New job", and the job screen.
 *
 * The job screen shows the status, cost against budget, open decisions at the top with their
 * options, "What I did" with record links (updated while the job works), the second check's
 * findings, and the drafts with "Send for approval". */

export const JOB_POLL_MS = 3000;
const RUNNING = ["requested", "working", "checking"];

export class JakhJobs extends Component {
    static template = "jakh_assistant.Jobs";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.isRtl = (user.context.lang || "").startsWith("ar");
        const jobId = this.props.action?.params?.job_id || false;
        this.state = proxy({
            mode: jobId ? "job" : "list", jobs: [], job: null, jobId, types: [], error: "", busy: false,
            form: { type: "payment_application", project_id: "", contract_id: "", period_end: "", event: "",
                    event_date: "", notice_kind: "delay" },
            projects: [], contracts: [],
        });
        this.timer = null;
        onWillStart(() => this.load());
        onWillUnmount(() => this.stop());
    }

    get dir() {
        return this.isRtl ? "rtl" : "ltr";
    }

    async load() {
        this.state.error = "";
        if (this.state.mode === "job") {
            await this.loadJob();
        } else {
            this.state.jobs = await this.orm.searchRead("jakh.assistant.job", [],
                ["name", "type", "owner_id", "status", "cost_usd", "budget_usd", "latest_step"], { order: "id desc", limit: 80 });
        }
    }

    async loadJob() {
        this.stop();
        try {
            this.state.job = await this.orm.silent.call("jakh.assistant.job", "screen", [[this.state.jobId]]);
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("You can't open this job.");
            return;
        }
        if (RUNNING.includes(this.state.job.status)) {
            this.timer = browser.setTimeout(() => this.loadJob(), JOB_POLL_MS);
        }
    }

    stop() {
        if (this.timer) {
            browser.clearTimeout(this.timer);
            this.timer = null;
        }
    }

    statusLabel(job) {
        const words = {
            requested: _t("Requested"), working: _t("Working"), waiting: _t("Waiting for decision"),
            checking: _t("Checking"), ready: _t("Ready"), approved: _t("Approved"), cancelled: _t("Cancelled"),
            failed: _t("Failed"),
        };
        return words[job.status] || job.status;
    }

    typeLabel(type) {
        return { payment_application: _t("Payment application"), notice_of_claim: _t("Notice of claim or delay") }[type] || type;
    }

    money(value) {
        return `$${Number(value || 0).toFixed(2)}`;
    }

    async openJob(jobId) {
        this.state.mode = "job";
        this.state.jobId = jobId;
        await this.load();
    }

    async backToList() {
        this.stop();
        this.state.mode = "list";
        this.state.job = null;
        await this.load();
    }

    async newJob() {
        this.state.mode = "new";
        this.state.types = await this.orm.call("jakh.assistant.job", "job_types", []);
        this.state.projects = await this.orm.searchRead("project.project", [], ["display_name"], { limit: 200, order: "name" });
    }

    async onProject() {
        const projectId = Number(this.state.form.project_id) || false;
        this.state.form.contract_id = "";
        this.state.contracts = projectId ? await this.orm.searchRead("jakh.project.contract",
            [["project_id", "=", projectId], ["state", "=", "active"]], ["display_name"], { limit: 50 }) : [];
    }

    async start() {
        const form = this.state.form;
        const inputs = { project_id: Number(form.project_id) || false };
        if (form.type === "payment_application") {
            Object.assign(inputs, { contract_id: Number(form.contract_id) || false, period_end: form.period_end });
        } else {
            Object.assign(inputs, { event: form.event, event_date: form.event_date, notice_kind: form.notice_kind });
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const jobId = await this.orm.call("jakh.assistant.job", "start", [form.type, inputs]);
            await this.openJob(jobId);
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("The job could not start.");
        } finally {
            this.state.busy = false;
        }
    }

    async run(method, args = []) {
        this.state.error = "";
        try {
            const result = await this.orm.call("jakh.assistant.job", method, [[this.state.jobId], ...args]);
            if (result && typeof result === "object" && result.type) {
                await this.action.doAction(result);
            }
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("That could not be done.");
        }
        await this.loadJob();
    }

    decide(decision, option) {
        return this.run("decide", [decision.id, option]);
    }

    sendDraft(draft) {
        return this.run("send_draft", [draft.model, draft.id]);
    }

    openDraft(draft) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: draft.model, res_id: draft.id,
                                      views: [[false, "form"]], target: "current" });
    }

    safeUrl(url) {
        return safeUrl(url);
    }
}

registry.category("actions").add("jakh_assistant.jobs", JakhJobs);
