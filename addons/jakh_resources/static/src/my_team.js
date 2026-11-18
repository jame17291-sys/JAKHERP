/** @odoo-module **/
import { Component, onMounted, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { makeContext } from "@web/core/context";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/**
 * My team (R44): a manager's direct reports and their reports, each with the parts the manager may read
 * (time off, expenses, equipment and devices, vehicles, contract, attendance, timesheets, training, skills,
 * experience). Every figure comes from jakh.my.team.get_data, read with the manager's own access; a click opens
 * the native records behind it.
 */
export class JakhMyTeam extends Component {
    static template = "jakh_resources.MyTeam";
    props = useProps(standardActionServiceProps);
    state = proxy({ loading: true, error: "", filter: "all", query: "",
        data: { people: [], parts: [], totals: {}, targets: {}, manager: false, notice: "" } });
    filters = [
        { key: "all", label: _t("Everyone") },
        { key: "direct", label: _t("Direct reports") },
        { key: "attention", label: _t("Waiting for me") },
        { key: "away", label: _t("On leave today") },
    ];
    refreshRevision = 0;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        onMounted(() => { this.refresh(); });
    }

    async refresh() {
        const revision = ++this.refreshRevision;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("jakh.my.team", "get_data", []);
            if (revision === this.refreshRevision) {
                this.state.data = data;
            }
        } catch (error) {
            if (revision === this.refreshRevision) {
                this.state.error = error.message || _t("My team could not be loaded.");
            }
        } finally {
            if (revision === this.refreshRevision) {
                this.state.loading = false;
            }
        }
    }

    get people() {
        const query = (this.state.query || "").trim().toLocaleLowerCase();
        return (this.state.data.people || []).filter((person) => {
            if (this.state.filter === "direct" && person.level !== 1) { return false; }
            if (this.state.filter === "attention" && !person.attention) { return false; }
            if (this.state.filter === "away" && !person.on_leave) { return false; }
            if (!query) { return true; }
            return [person.name, person.job_title, person.department, person.manager]
                .some((value) => (value || "").toLocaleLowerCase().includes(query));
        });
    }

    setFilter(key) { this.state.filter = key; }

    onSearch(ev) { this.state.query = ev.target.value; }

    initials(name) {
        return (name || "").trim().split(/\s+/u).slice(0, 2).map((word) => [...word][0] || "").join("");
    }

    imageFailed(ev) {
        // Show the initials once; never retry the image.
        ev.target.closest(".jakh-team-avatar")?.classList.add("jakh-team-avatar-initials");
    }

    peopleDetail(totals) {
        return _t("Direct: %s · Through them: %s", totals.direct || 0, totals.second || 0);
    }

    onLeaveDetail(totals) { return _t("On leave today: %s", totals.on_leave || 0); }

    waitingLabel(count) { return _t("Waiting for you: %s", count); }

    reviewLabel(count) { return _t("Review (%s)", count); }

    partsLabel(parts) { return _t("Shown for your team: %s", parts.map((part) => part.label).join(" · ")); }

    levelLabel(person) {
        return person.level === 1 ? _t("Direct report") : _t("Reports to %s", person.manager);
    }

    /** Open the native records behind a figure: the existing window action when the server named one the user may
     * load (with the figure's domain instead of its default filters), else the model's default list and form. */
    async open(target) {
        if (!target) { return; }
        if (target.action) {
            const result = await rpc("/web/action/load", { action_id: target.action });
            result.domain = target.domain;
            result.name = target.name;
            result.useSampleModel = false;
            result.help = _t("No records match for your access.");
            result.context = makeContext([result.context || {}], user.context);
            for (const key of Object.keys(result.context)) {
                if (key.startsWith("search_default_")) {
                    delete result.context[key];
                }
            }
            result.context.search_disable_custom_filters = true;
            return this.action.doAction(result);
        }
        return this.action.doAction({
            type: "ir.actions.act_window", name: target.name, res_model: target.model, domain: target.domain,
            views: [[false, "list"], [false, "form"]], target: "current",
        });
    }

    openPerson(person) {
        return this.action.doAction({
            type: "ir.actions.act_window", name: person.name, res_model: person.profile.model, res_id: person.profile.id,
            views: [[false, "form"]], target: "current",
        });
    }
}

registry.category("actions").add("jakh_my_team", JakhMyTeam);
