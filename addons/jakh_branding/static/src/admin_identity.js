/** @odoo-module **/

import { BaseImportModel } from "@base_import/import_model";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";

patch(BaseImportModel.prototype, {
    _getCSVFormattingOptions() {
        const options = super._getCSVFormattingOptions(...arguments);
        // This method creates native option descriptors for a new import.
        // Replace only display help; parsing, defaults and user values remain.
        options.date_format.help = _t("Use YYYY for the year, MM for the month and DD for the day. Include separators such as a dot, slash or dash. You can use a custom format or leave this empty so JAKH ERP detects the format.");
        options.datetime_format.help = _t("Use HH for hours in a 24-hour system, or II with 'p' for a 12-hour system. You can use a custom format or leave this empty so JAKH ERP detects the format.");
        return options;
    },
});
