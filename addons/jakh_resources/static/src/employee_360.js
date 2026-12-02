/** @odoo-module **/
import { Component, onMounted, proxy, untrack, useEffect, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { makeContext } from "@web/core/context";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/**
 * Employee 360 (R45): the "Overview" tab of the employee record. Every part comes from jakh.employee.360.get_data,
 * read with the viewer's own access (a part the viewer may not read is left out); a click opens the native records.
 */

/** The window action that opens a target: the named action the viewer may load, with the target's domain and
 * without its default filters, else the model's list and form. */
export async function targetAction(target) {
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
        return result;
    }
    return {
        type: "ir.actions.act_window", name: target.name, res_model: target.model, domain: target.domain,
        views: [[false, "list"], [false, "form"]], target: "current",
    };
}

/** The sections that need attention first, then the others in the server's order. */
export function orderSections(sections) {
    return [...(sections || [])].sort((a, b) => (b.attention > 0) - (a.attention > 0));
}

export class JakhEmployee360 extends Component {
    static template = "jakh_resources.Employee360";
    props = useProps(standardWidgetProps);
    state = proxy({ loading: true, error: "", data: null });
    revision = 0;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        useEffect(() => {
            const resId = this.props.record.resId;
            untrack(() => this.load(resId));
        });
    }

    async load(resId) {
        const revision = ++this.revision;
        if (!resId) {
            this.state.loading = false;
            this.state.data = null;
            return;
        }
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("jakh.employee.360", "get_data", [resId]);
            if (revision === this.revision) {
                this.state.data = data;
            }
        } catch (error) {
            if (revision === this.revision) {
                this.state.error = error.data?.message || error.message || _t("The overview could not be loaded.");
            }
        } finally {
            if (revision === this.revision) {
                this.state.loading = false;
            }
        }
    }

    get sections() {
        return orderSections(this.state.data?.sections);
    }

    attentionLabel(count) {
        return _t("Needs attention: %s", count);
    }

    countLabel(count) {
        return _t("Records: %s", count);
    }

    async open(target) {
        if (!target) {
            return;
        }
        return this.action.doAction(await targetAction(target));
    }
}

/** Selects the person's company in the switcher (a company the user already has), then opens the person again:
 * the employee record for HR and administrators, the public profile otherwise. */
export class JakhOpenInCompany extends Component {
    static template = "jakh_resources.OpenInCompany";
    props = useProps(standardActionServiceProps);

    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        onMounted(() => this.run());
    }

    async run() {
        const params = this.props.action?.params || {};
        const companyId = params.company_id;
        const active = user.activeCompanies.map((company) => company.id);
        const allowed = user.allowedCompanies.map((company) => company.id);
        if (companyId && allowed.includes(companyId) && !active.includes(companyId)) {
            await user.activateCompanies([...active, companyId], { includeChildCompanies: false, reload: false });
        }
        const next = await this.orm.call("hr.employee.public", "action_jakh_open_profile", [[params.employee_id]]);
        return this.action.doAction(next, { clearBreadcrumbs: false, stackPosition: "replaceCurrentAction" });
    }
}

registry.category("view_widgets").add("jakh_employee_360", { component: JakhEmployee360 });
registry.category("actions").add("jakh_open_in_company", JakhOpenInCompany);
