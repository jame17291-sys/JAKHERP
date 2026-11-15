/** @odoo-module **/

import { Component, proxy } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useBus, useService } from "@web/core/utils/hooks";

import { aiEvents, currentScreen, loadUiState } from "./ai_context";

const FAST_POLL_MS = 3000;
const SLOW_POLL_MS = 15000;
const FAST_POLL_LIMIT_MS = 120000;
const HIGHLIGHT_MS = 2500;

export function labels() {
    return {
        verdict: {
            no_issues_found: _t("No issues found"),
            proceed_with_checks: _t("Proceed with checks"),
            hold: _t("Hold"),
            for_information: _t("For information"),
        },
        severity: { critical: _t("Critical"), high: _t("High"), medium: _t("Medium"), low: _t("Low") },
        result: { hit: _t("Needs attention"), clear: _t("Clear"), not_evaluable: _t("Not evaluable") },
        category: {
            commercial: _t("Commercial"), cost: _t("Cost"), time: _t("Time"), contractual: _t("Contractual"),
            cash: _t("Cash"), authority: _t("Authority"), evidence: _t("Evidence"), quality: _t("Quality"),
            hse: _t("Health and safety"), data_quality: _t("Data quality"), pattern: _t("Pattern"),
            security_notice: _t("Security notice"),
        },
        owner: {
            you: _t("You"), project_manager: _t("Project manager"), quantity_surveyor: _t("Quantity surveyor"),
            commercial_manager: _t("Commercial manager"), procurement: _t("Procurement"), finance: _t("Finance"),
            site_engineer: _t("Site engineer"), planner: _t("Planner"), storekeeper: _t("Storekeeper"),
            quality_hse: _t("Quality and HSE"), document_controller: _t("Document controller"), plant: _t("Plant"),
            hr: _t("HR"), approver: _t("Approver"), administrator: _t("Administrator"),
        },
        confidence: { confirmed_by_data: _t("Confirmed by data"), needs_verification: _t("Needs verification") },
    };
}

/** The AI review side panel: the checks at once, then the AI part when the queued review finishes. */
export class JakhAiPanel extends Component {
    static template = "jakh_ai.Panel";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.busService = useService("bus_service");
        this.ui = useService("ui");
        this.returnFocus = null;
        this.labels = labels();
        this.isRtl = (user.context.lang || "").startsWith("ar");
        this.state = proxy({
            open: false, loading: false, error: "", payload: null, ui: null, screen: null, showChecks: false,
            consentBusy: false, copied: false, votes: {}, status: "",
        });
        this.timer = null;
        this.startedAt = 0;
        useBus(aiEvents, "jakh-ai:open", () => this.toggle());
        this.onNotification = (payload) => {
            if (this.state.payload && payload?.review_id === this.state.payload.review_id) {
                this.refresh();
            }
        };
        this.busService.subscribe("jakh_ai.review", this.onNotification);
    }

    get dir() {
        return this.isRtl ? "rtl" : "ltr";
    }

    /** On a phone the panel covers the screen: it is a modal dialog there, a side panel elsewhere. */
    get isNarrow() {
        return Boolean(this.ui?.isSmall);
    }

    onKeydown(ev) {
        if (ev.key === "Escape") {
            ev.stopPropagation();
            ev.preventDefault?.();
            this.close();
        }
    }

    get payload() {
        return this.state.payload || {};
    }

    get result() {
        return this.payload.result || null;
    }

    get counts() {
        const counts = { hit: 0, clear: 0, not_evaluable: 0 };
        for (const check of this.payload.checks || []) {
            counts[check.result] = (counts[check.result] || 0) + 1;
        }
        return counts;
    }

    get checksSummary() {
        const { hit, clear, not_evaluable } = this.counts;
        const total = hit + clear + not_evaluable;
        return _t("%(total)s checks: %(hit)s need attention, %(clear)s clear, %(unknown)s not evaluable", {
            total, hit, clear, unknown: not_evaluable,
        });
    }

    get hitChecks() {
        return (this.payload.checks || []).filter((check) => check.result === "hit");
    }

    get statusLine() {
        const payload = this.payload;
        if (this.state.loading) {
            return _t("Collecting what you can see…");
        }
        if (!payload.state) {
            return "";
        }
        if (payload.state === "queued") {
            return payload.queue_position > 1
                ? _t("Checks done. AI review queued: %(position)s in line.", { position: payload.queue_position })
                : _t("Checks done. AI is reviewing…");
        }
        if (payload.state === "running") {
            return _t("Checks done. AI is reviewing…");
        }
        if (payload.state === "done") {
            return payload.cached ? _t("AI review done (saved answer for the same data).") : _t("AI review done.");
        }
        if (payload.state === "checks_only") {
            return payload.reason_text || _t("JAKH checks only. No data left the system.");
        }
        return payload.error || "";
    }

    toggle() {
        if (this.state.open) {
            this.close();
        } else {
            this.openPanel();
        }
    }

    async openPanel() {
        // Keyboard and screen-reader users land in the panel, and go back where they were on close.
        this.returnFocus = document.activeElement || null;
        this.state.open = true;
        browser.setTimeout(() => document.querySelector(".jakh-ai-panel #jakh-ai-title")?.focus?.(), 0);
        this.state.error = "";
        this.state.ui = await loadUiState(this.orm);
        await this.run(false);
    }

    close() {
        this.state.open = false;
        this.stopPolling();
        const target = this.returnFocus;
        this.returnFocus = null;
        target?.focus?.();
    }

    async run(regenerate) {
        if (this.state.loading) {
            return;
        }
        this.stopPolling();
        this.state.loading = true;
        this.state.error = "";
        this.state.payload = null;
        this.state.votes = {};
        try {
            const screen = await currentScreen(this.action);
            this.state.screen = screen;
            if (!screen) {
                this.state.payload = { state: "help", finished: true, message: _t("This screen has no business records to review. No data is sent and no AI is used here.") };
                return;
            }
            const payload = await this.orm.call("jakh.ai.review", "request_review", [screen], { regenerate });
            this.state.payload = payload;
            if (!payload.finished) {
                this.startPolling();
            }
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("The review could not be started.");
        } finally {
            this.state.loading = false;
        }
    }

    regenerate() {
        return this.run(true);
    }

    startPolling() {
        this.startedAt = Date.now();
        this.schedulePoll();
    }

    schedulePoll() {
        const elapsed = Date.now() - this.startedAt;
        // The bus says when the review finishes; polling is the fallback, slower after two minutes,
        // and continues while the panel is open (a queue can be longer than two minutes).
        this.timer = browser.setTimeout(() => this.refresh(true), elapsed < FAST_POLL_LIMIT_MS ? FAST_POLL_MS : SLOW_POLL_MS);
    }

    stopPolling() {
        if (this.timer) {
            browser.clearTimeout(this.timer);
            this.timer = null;
        }
    }

    async refresh(fromTimer = false) {
        const current = this.state.payload;
        if (!current?.review_id || !this.state.open) {
            return;
        }
        if (!fromTimer) {
            this.stopPolling();
        }
        try {
            const payload = await this.orm.call("jakh.ai.review", "review_status", [current.review_id]);
            if (this.state.payload?.review_id === payload.review_id) {
                this.state.payload = { ...payload, dirty: current.dirty };
            }
            if (!payload.finished && this.state.open) {
                this.stopPolling();
                this.schedulePoll();
            } else {
                this.stopPolling();
            }
        } catch {
            if (this.state.open) {
                this.schedulePoll();
            }
        }
    }

    async acceptDisclosure() {
        if (this.state.consentBusy || !this.state.ui?.disclosure) {
            return;
        }
        this.state.consentBusy = true;
        try {
            this.state.ui = await this.orm.call("jakh.ai.review", "accept_disclosure", [this.state.ui.disclosure.version]);
            await loadUiState(this.orm, { refresh: true });
            await this.run(false);
        } finally {
            this.state.consentBusy = false;
        }
    }

    declineDisclosure() {
        if (this.state.ui) {
            this.state.ui = { ...this.state.ui, consent_dismissed: true };
        }
    }

    get showDisclosure() {
        const ui = this.state.ui;
        return Boolean(ui?.consent_required && !ui.consent_dismissed);
    }

    /** Evidence on the open record highlights its field; anything else opens the record (navigation only). */
    openEvidence(item) {
        const screen = this.state.screen || {};
        if (item.field && screen.kind === "window" && screen.view_type === "form" && item.model === screen.model && item.res_id === screen.res_id) {
            const element = document.querySelector(`.o_form_view .o_field_widget[name="${CSS.escape(item.field)}"]`);
            if (element) {
                element.scrollIntoView({ behavior: "smooth", block: "center" });
                element.classList.add("jakh-ai-highlight");
                browser.setTimeout(() => element.classList.remove("jakh-ai-highlight"), HIGHLIGHT_MS);
                return;
            }
        }
        if (item.model && item.res_id) {
            this.action.doAction({ type: "ir.actions.act_window", res_model: item.model, res_id: item.res_id, views: [[false, "form"]], target: "current" });
        }
    }

    evidenceTitle(item) {
        return item.value ? `${item.label}: ${item.value}` : item.label;
    }

    async vote(finding, vote) {
        const key = finding.finding_key;
        if (!key || !this.payload.review_id) {
            return;
        }
        this.state.votes[key] = vote;
        try {
            await this.orm.call("jakh.ai.review", "give_feedback", [this.payload.review_id, key, vote]);
        } catch {
            delete this.state.votes[key];
        }
    }

    plainText() {
        const lines = [];
        const payload = this.payload;
        lines.push(`${_t("AI review")}: ${payload.title || ""}`);
        if (this.result) {
            lines.push(this.result.headline);
            for (const line of this.result.summary || []) {
                lines.push(`- ${line}`);
            }
            for (const finding of this.result.findings || []) {
                lines.push(`[${this.labels.severity[finding.severity]}] ${finding.title}: ${finding.suggested_action}`);
            }
        } else {
            for (const check of this.hitChecks) {
                lines.push(`[${this.labels.severity[check.severity]}] ${check.label}`);
            }
        }
        lines.push(browser.location.href);
        // Only an AI answer is called AI-generated: checks-only mode shows JAKH's fixed checks alone.
        lines.push(this.result
            ? _t("AI-generated from what your role can see. Check before you decide.")
            : _t("JAKH's fixed checks, from what your role can see. Check before you decide."));
        return lines.join("\n");
    }

    async copy() {
        try {
            await browser.navigator.clipboard.writeText(this.plainText());
            this.state.copied = true;
            browser.setTimeout(() => (this.state.copied = false), 2000);
        } catch {
            this.state.copied = false;
        }
    }

    measuredText(check) {
        return Object.entries(check.measured || {})
            .map(([label, value]) => `${label}: ${Array.isArray(value) ? value.join(", ") : value}`)
            .join(" · ");
    }
}

registry.category("main_components").add("jakh_ai.Panel", { Component: JakhAiPanel });
