/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { DashboardLoader, Status } from "@spreadsheet_dashboard/bundle/dashboard_action/dashboard_loader_service";
import { DashboardSearchModel } from "@spreadsheet_dashboard/bundle/dashboard_action/dashboard_search_model";

patch(DashboardLoader.prototype, {
    async _loadDashboardData(dashboardId) {
        // ORM carries the selected company. The native HTTP template download uses the user's default company.
        const dashboard = this._getDashboard(dashboardId);
        dashboard.status = Status.Loading;
        try {
            const result = await this.orm.call("spreadsheet.dashboard", "get_jakh_dashboard_data", [dashboardId]);
            if (!result) {
                return await super._loadDashboardData(dashboardId);
            }
            dashboard.translationNamespace = result.translation_namespace;
            dashboard.jakhCode = result.jakh_construction_code;
            dashboard.model = this._createSpreadsheetModel(result.snapshot, result.revisions, this.getModelConfig(result));
            dashboard.status = Status.Loaded;
            dashboard.isSample = false;
            dashboard.searchModel = new DashboardSearchModel(this.env, this.orm, dashboard.model);
            dashboard.searchModel.loadFavoritesForDashboard(dashboardId);
        } catch (error) {
            dashboard.error = error;
            dashboard.status = Status.Error;
            throw error;
        }
    },
});
