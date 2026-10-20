/** @odoo-module **/

import "@web/public/error_notifications";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";

// Preserve the native refresh callback, close behavior and exception mapping.
// Only the two product-facing strings change on public session notifications.
const notifications = registry.category("error_notifications");
for (const key of ["odoo.http.session.SessionExpiredException", "werkzeug.exceptions.Forbidden"]) {
    const original = notifications.get(key);
    notifications.add(key, {
        ...original,
        title: _t("JAKH ERP Session Expired"),
        message: _t("Your JAKH ERP session expired. The current page is about to be refreshed."),
    }, { force: true });
}
