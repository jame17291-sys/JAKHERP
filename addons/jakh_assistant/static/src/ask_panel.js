/** @odoo-module **/

import { Component, proxy } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useBus, useService } from "@web/core/utils/hooks";

import { currentScreen } from "@jakh_ai/ai_context";

/** Ask (JA-18, JA-81, JA-82, JA-83): the panel that answers questions about JAKH data.
 *
 * Opened from the ⌘K command bar (an "Ask JAKH" line under what you type) or the Ask button. The
 * question goes to the server with the current screen; the server reads only what the person can
 * open. The answer streams in (the panel polls it), then shows its numbered sources, the
 * confidence line, up to three actions, follow-up questions and "How I worked this out". Every
 * figure links to the record or document page it came from. */

export const askEvents = new EventTarget();
export const POLL_MS = 400;

export function openAsk(question = "") {
    askEvents.dispatchEvent(new CustomEvent("jakh-ask:open", { detail: { question } }));
}

/** Only JAKH's own links are followed: a path on this site, or this site's address. */
export function safeUrl(url) {
    const text = String(url || "");
    if (text.startsWith("/") && !text.startsWith("//")) {
        return text;
    }
    try {
        const parsed = new URL(text);
        return parsed.origin === browser.location.origin ? parsed.href : "";
    } catch {
        return "";
    }
}

export function activityText(activity) {
    const words = {
        search_records: _t("Searching records…"),
        get_record: _t("Opening a record…"),
        run_report: _t("Running a report…"),
        search_documents: _t("Searching documents…"),
        read_document: _t("Reading a document…"),
        list_site_events: _t("Reading site events…"),
        answer_panel: _t("Finishing the answer…"),
        draft_record: _t("Drafting…"),
        propose_action: _t("Asking for approval…"),
        fix_field: _t("Fixing a field…"),
        notify: _t("Sending a note…"),
        suggest_fact: _t("Finishing the answer…"),
        offer_job: _t("Preparing a job…"),
        checking: _t("Checking the figures against JAKH…"),
    };
    return words[activity] || (activity ? _t("Working…") : _t("Thinking…"));
}

export class JakhAskPanel extends Component {
    static template = "jakh_assistant.AskPanel";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.ui = useService("ui");
        this.isRtl = (user.context.lang || "").startsWith("ar");
        this.state = proxy({
            open: false, ui: null, turns: [], conversationId: false, question: "", busy: false, error: "",
            openSteps: {}, facts: {},
        });
        this.timer = null;
        this.returnFocus = null;
        useBus(askEvents, "jakh-ask:open", (ev) => this.openPanel(ev.detail?.question || ""));
    }

    get dir() {
        return this.isRtl ? "rtl" : "ltr";
    }

    get isNarrow() {
        return Boolean(this.ui?.isSmall);
    }

    get running() {
        return this.state.turns.some((turn) => turn.role === "assistant" && !turn.finished);
    }

    async openPanel(question) {
        this.returnFocus = document.activeElement || null;
        this.state.open = true;
        this.state.error = "";
        this.state.ui = await this.orm.call("jakh.assistant.ask", "ui_state", []);
        if (question && !this.state.ui.samples) {
            this.state.question = question;
            if (this.state.ui.mode === "ready") {
                await this.submit();
            }
        }
        browser.setTimeout(() => document.querySelector(".jakh-ask-panel textarea")?.focus?.(), 0);
    }

    close() {
        this.state.open = false;
        this.stopPolling();
        const target = this.returnFocus;
        this.returnFocus = null;
        target?.focus?.();
    }

    newThread() {
        this.stopPolling();
        this.state.turns = [];
        this.state.conversationId = false;
        this.state.error = "";
    }

    onKeydown(ev) {
        if (ev.key === "Escape") {
            ev.stopPropagation();
            this.close();
        }
    }

    onInputKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.submit();
        }
    }

    async acceptDisclosure() {
        this.state.ui = await this.orm.call("jakh.assistant.ask", "accept_disclosure", [this.state.ui.disclosure.version]);
        if (!this.state.ui.samples && this.state.question && this.state.ui.mode === "ready") {
            await this.submit();
        }
    }

    async submit(text) {
        const question = String(text ?? this.state.question ?? "").trim();
        if (!question || this.state.busy || this.running) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const screen = this.state.ui.samples ? null : await currentScreen(this.action);
            const result = await this.orm.call("jakh.assistant.ask", "ask", [question], {
                conversation_id: this.state.conversationId || false, screen,
            });
            this.state.conversationId = result.conversation_id;
            this.state.turns.push({ role: "user", text: question });
            this.state.turns.push({ role: "assistant", message_id: result.message_id, finished: false, text: "", activity: "" });
            this.state.question = "";
            this.schedulePoll();
            if (this.state.ui.samples) {
                this.state.ui = await this.orm.call("jakh.assistant.ask", "ui_state", []);
            }
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("The question could not be sent.");
        } finally {
            this.state.busy = false;
        }
    }

    schedulePoll() {
        this.stopPolling();
        this.timer = browser.setTimeout(() => this.poll(), POLL_MS);
    }

    stopPolling() {
        if (this.timer) {
            browser.clearTimeout(this.timer);
            this.timer = null;
        }
    }

    async poll() {
        const turn = this.state.turns.findLast((item) => item.role === "assistant" && !item.finished);
        if (!turn || !this.state.open) {
            return;
        }
        try {
            const payload = await this.orm.silent.call("jakh.assistant.ask", "poll", [turn.message_id]);
            Object.assign(turn, payload);
        } catch {
            // A missed poll is retried; the server marks an answer that never finishes as failed.
        }
        if (!turn.finished) {
            this.schedulePoll();
        }
    }

    async openRecord(action) {
        try {
            const target = await this.orm.call("jakh.assistant.ask", "open_action", [action.record_type, action.record_id]);
            await this.action.doAction(target);
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("You can't open this record.");
        }
    }

    jobInputs(offer) {
        const labels = {
            contract_id: _t("Contract"), period_end: _t("Period ends"), event: _t("What happened"),
            event_date: _t("When"), notice_kind: _t("Kind"),
        };
        const kinds = { claim: _t("Claim"), delay: _t("Delay") };
        return Object.entries(offer.inputs || {})
            .filter(([name]) => name in labels)
            .map(([name, value]) => ({ name, label: labels[name], value: name === "notice_kind" ? kinds[value] || value : String(value) }));
    }

    /** The person confirms the job Ask offered (JA-62); only then does it start. */
    async startJob(turn) {
        const offer = turn.job_offer;
        turn.jobStarted = true;
        try {
            const inputs = { project_id: offer.inputs.project_id, ...offer.inputs };
            const jobId = await this.orm.call("jakh.assistant.job", "start", [offer.job_type, inputs], {
                conversation_id: this.state.conversationId || false,
            });
            await this.action.doAction({ type: "ir.actions.client", tag: "jakh_assistant.jobs", params: { job_id: jobId } });
        } catch (error) {
            turn.jobStarted = false;
            this.state.error = error?.data?.message || error?.message || _t("The job could not start.");
        }
    }

    /** "Remember this?" (JA-42): the fact is saved only after a yes. */
    async remember(fact, yes) {
        try {
            await this.orm.call("jakh.assistant.fact", "remember", [fact.id, yes]);
            this.state.facts[fact.id] = yes ? _t("Saved. Administrators see it in Trust settings.") : _t("Not saved.");
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("That could not be saved.");
        }
    }

    toggleSteps(turn) {
        this.state.openSteps[turn.message_id] = !this.state.openSteps[turn.message_id];
    }

    confidenceText(panel) {
        const words = { high: _t("High confidence"), medium: _t("Medium confidence"), low: _t("Low confidence") };
        return words[panel?.confidence] || "";
    }

    activityText(turn) {
        return activityText(turn.activity);
    }

    safeUrl(url) {
        return safeUrl(url);
    }
}

registry.category("main_components").add("jakh_assistant.AskPanel", { Component: JakhAskPanel });

/** ⌘K: under what the person typed, "Ask JAKH: <their words>" sends it to Ask. */
registry.category("command_categories").add("jakh_ask", { name: _t("Ask JAKH") }, { sequence: 5 });
registry.category("command_provider").add("jakh_ask", {
    provide(options = {}) {
        const text = String(options.searchValue || "").trim();
        if (text.length < 3) {
            return [];
        }
        return [{
            name: _t("Ask JAKH: %(question)s", { question: text }),
            category: "jakh_ask",
            action: () => openAsk(text),
        }];
    },
});

/** The Ask button beside AI review, on every screen where Ask is not switched off. */
export class JakhAskButton extends Component {
    static template = "jakh_assistant.AskButton";

    setup() {
        this.orm = useService("orm").silent;
        this.state = proxy({ mode: "off" });
        this.label = _t("Ask");
        this.hint = _t("Ask JAKH a question about your projects, money and documents. Also in the command bar (Ctrl+K).");
        this.orm.call("jakh.assistant.ask", "ui_state", []).then((ui) => {
            this.state.mode = ui.mode || "off";
        }).catch(() => {});
    }

    open() {
        openAsk("");
    }
}

registry.category("systray").add("jakh_assistant.button", { Component: JakhAskButton }, { sequence: 5 });
