/** @odoo-module **/

import { Component, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { getFirstActionMenu, iconForMenu } from "@jakh_core/navigation";

/** The main journeys through JAKH, step by step. Each step opens its screen when the user can. */
export function journeys() {
    return [
        { key: "find", icon: "search", title: _t("Find anything"), steps: [
            [_t("Open the home screen"), _t("Every app you can use is an icon. Areas such as Commercial or Procurement open a page listing their sections."), "home"],
            [_t("Search from anywhere"), _t("Click Search at the top, or press Ctrl+K then /. Type part of a menu name or a document number; po:, inv: or prj: narrow the search to one type."), "search"],
            [_t("Filter and group lists"), _t("Every list has filters such as Waiting for approval and Created by me, group-bys and a filter panel by project and status. Save a search as a favourite."), "jakh_operations.menu_purchase_requests"],
        ] },
        { key: "tender", icon: "calculate", title: _t("From tender to budget"), steps: [
            [_t("Record the opportunity"), _t("Create the tender opportunity in CRM with the client and dates."), "crm.crm_menu_root"],
            [_t("Load the client's BOQ"), _t("Upload the BOQ workbook, preview the rows JAKH reads, review and commit them to a tender study."), "jakh_estimate.menu_boq_intake"],
            [_t("Build the rates"), _t("In the tender study, give each line a cost code and its resources: material, labour, equipment and subcontract. Set indirect cost, overhead and profit."), "jakh_estimate.menu_boq_estimates"],
            [_t("Approve and hand over"), _t("Submit, approve and lock the study, then Create quotation & project. JAKH creates the project, its WBS budget lines and the contract."), "jakh_estimate.menu_boq_estimates"],
            [_t("Set up the project"), _t("Follow the project set-up checklist: contract finance terms, team and access."), "jakh_workflow.menu_project_onboarding"],
            [_t("Release the budget"), _t("Release the WBS lines so requisitions and costs can be charged to them."), "jakh_core.menu_wbs"],
            [_t("Watch cost and forecast"), _t("The project cost report (CVR) shows budget, commitments, actual cost, forecast at completion and margin per WBS line."), "jakh_operations.menu_project_control_report"],
        ] },
        { key: "buy", icon: "shopping_cart", title: _t("Buy and use materials"), steps: [
            [_t("Raise a requisition"), _t("Request what the site needs against a released WBS line. Approval checks the remaining budget."), "jakh_operations.menu_purchase_requests"],
            [_t("Order from a supplier"), _t("A buyer releases the approved requisition to a purchase order."), "purchase.menu_purchase_root"],
            [_t("Receive on site"), _t("Record the delivery on a phone with a photo of the delivery note."), "jakh_operations.menu_site_receipts"],
            [_t("Issue to the work"), _t("Stores issue material from stock to a WBS line and BOQ item at stock value; returns reverse the cost."), "jakh_operations.menu_material_requests"],
        ] },
        { key: "paid", icon: "receipt_long", title: _t("Measure and get paid"), steps: [
            [_t("Check the contract"), _t("The contract holds the measured BOQ, retention and advance terms approved by finance."), "jakh_operations.menu_project_contracts"],
            [_t("Record variations"), _t("Record each change to the scope, price it and approve it before it can be certified."), "jakh_operations.menu_variations"],
            [_t("Issue a payment certificate"), _t("Measure cumulative progress per BOQ line, submit and approve. Invoicing and payment stay separate steps."), "jakh_operations.menu_payment_certificates"],
            [_t("Close the contract"), _t("Agree the final account, recover the advance and release retention."), "jakh_operations.menu_project_final_accounts"],
        ] },
        { key: "subcontract", icon: "group", title: _t("Manage subcontractors"), steps: [
            [_t("Agree finance terms"), _t("Set retention, advance and accounts for the subcontract order."), "jakh_operations.menu_subcontract_finance"],
            [_t("Record work done"), _t("Enter the subcontractor's work as service entries against their order."), "jakh_operations.menu_ses"],
            [_t("Certify and bill"), _t("Issue the supplier certificate from approved work; finance then posts the bill."), "jakh_operations.menu_subcontract_payment_certificates"],
        ] },
        { key: "plant", icon: "manufacturing", title: _t("Run plant and equipment"), steps: [
            [_t("Keep the plant register"), _t("List machines and crews with the accounts their cost posts to."), "jakh_operations.menu_plant_register"],
            [_t("Book plant to projects"), _t("Book a machine to a project and WBS line for set dates; approval checks capacity and breakdowns."), "jakh_operations.menu_resource_assignments"],
            [_t("Maintain it"), _t("Plan servicing by date or hour meter, record breakdowns and issue spare parts from stores."), "maintenance.menu_maintenance_title"],
        ] },
    ];
}

export class JakhGuides extends Component {
    static template = "jakh_core.Guides";
    props = useProps(standardActionServiceProps);
    state = proxy({ open: "find" });

    setup() {
        this.menu = useService("menu");
        this.action = useService("action");
        this.command = useService("command");
        this.journeys = journeys();
    }

    target(key) {
        if (key === "home" || key === "search") return key;
        const menu = this.menu.getAll().find((item) => item.xmlid === key);
        return menu ? (menu.actionID ? menu : getFirstActionMenu(this.menu.getMenuAsTree(menu.id))) : null;
    }

    iconFor(key) {
        const menu = this.menu.getAll().find((item) => item.xmlid === key);
        return key === "home" ? "apps" : key === "search" ? "search" : iconForMenu(menu);
    }

    go(key) {
        const target = this.target(key);
        if (target === "home") return this.action.doAction("jakh_core.action_home", { clearBreadcrumbs: true });
        if (target === "search") return this.command.openMainPalette({ searchValue: "/" });
        if (target) return this.menu.selectMenu(target);
    }
}

registry.category("actions").add("jakh_guides", JakhGuides);
