/** @odoo-module **/

/**
 * Switching to another browser tab while a form is still opening (demo walkthrough, 17 November 2026).
 *
 * When the tab is hidden, a form saves its changes (FormController.beforeVisibilityChange). While the form is
 * still loading its record there is nothing to save yet, but the engine reads the missing record and the
 * screen ends in "Something went wrong" (seen on invoices: AccountMoveFormController, reading
 * `activeFields` of undefined). Until the record is there, hiding the tab does nothing; afterwards the
 * engine's own save-on-hide runs unchanged.
 */
import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";

/** Whether the form has a record to save when the tab is hidden. */
export function hasLoadedRecord(controller) {
    return Boolean(controller?.model?.root?.activeFields);
}

patch(FormController.prototype, {
    async beforeVisibilityChange() {
        if (!hasLoadedRecord(this)) {
            return;
        }
        return super.beforeVisibilityChange(...arguments);
    },
});
