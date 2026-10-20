/** @odoo-module **/

/**
 * First-party interface copy only. The native import flow and browser
 * permission decisions keep their original implementations and controls.
 */
import { notificationPermissionService } from "@mail/core/common/notification_permission_service";
import { SaleFileUploadKanbanRenderer } from "@sale/views/sale_file_upload_kanban/sale_file_upload_kanban_renderer";
import { SaleFileUploadListRenderer } from "@sale/views/sale_file_upload_list/sale_file_upload_list_renderer";
import { markup } from "@odoo/owl";
import { BarcodeDialog } from "@web/core/barcode/barcode_dialog";
import { _t, appTranslateFn } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";

export function jakhPermissionNotification(message) {
    // Use the native module's translation context for comparison: a user may
    // request permission while the interface is in Arabic. Do not rewrite
    // arbitrary notifications, record content or error diagnostics.
    if (String(message) === String(appTranslateFn("Odoo will not send notifications on this device.", "mail"))) {
        return _t("JAKH ERP will not send notifications on this device.");
    }
    if (String(message) === String(appTranslateFn("Odoo will send notifications on this device!", "mail"))) {
        return _t("JAKH ERP will send notifications on this device.");
    }
    return message;
}

patch(notificationPermissionService, {
    start(env, services) {
        const notification = services.notification;
        // Only this service receives the adapted dependency. Other callers of
        // the notification service and the native permission flow are intact.
        return super.start(env, {
            ...services,
            notification: {
                ...notification,
                add(message, ...args) {
                    return notification.add(jakhPermissionNotification(message), ...args);
                },
            },
        });
    },
});

for (const Renderer of [SaleFileUploadListRenderer, SaleFileUploadKanbanRenderer]) {
    patch(Renderer.prototype, {
        setup() {
            super.setup();
            this.dropZoneDescription = _t("Import a PDF containing an attached UBL Request for Quotation file. Review the customer details and order lines created from the document before confirming.");
        },
    });
}

patch(BarcodeDialog.prototype, {
    onError(error) {
        // The native handler receives the original Error and controls scanner
        // availability. Only its exact permission-denial display copy changes.
        const result = super.onError(error);
        const permissionMessage = appTranslateFn("Could not start scanning. %(message)s", "web", {
            message: appTranslateFn("Odoo needs your authorization first.", "web"),
        });
        if (this.state.errorMessage === String(permissionMessage)) {
            this.state.errorMessage = _t("Allow camera access in your browser to scan barcodes.");
        }
        return result;
    },
});

// Project already supplies this tour in its backend assets. Do not load or
// register a tour for branding, and leave absent/custom tour steps untouched.
const projectTours = registry.category("web_tour.tours");
if (projectTours.contains("project_tour")) {
    patch(projectTours.get("project_tour"), {
        steps(...args) {
            return super.steps(...args).map((step) => {
                const original = appTranslateFn("You have unsaved changes - no worries! Odoo will automatically save it as you navigate.<br/> You can discard these changes from here or manually save your task.<br/>Let's save it manually.", "project");
                if (step.trigger !== ".o_form_button_save" || step.run !== "click" ||
                    String(step.content) !== String(original)) {
                    return step;
                }
                return {
                    ...step,
                    content: markup(_t("You have unsaved changes. Save the task to keep your changes, or discard them before leaving.")),
                };
            });
        },
    });
}
