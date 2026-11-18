/** Only the ERP administrator deletes (R44, the owner's rule of 18 November 2026).
 *
 * Everyone else no longer sees Edit or Delete on posted messages and notes (nor the link-preview remove), nor the
 * "x" on attachments that are already on a record or a message. Files still pending in a composer or an unsent
 * scheduled message stay removable. The server refuses the same actions regardless of this screen
 * (jakh_core/models/delete_guard.py); Delete in lists, forms, kanban and calendar is hidden by the server's view
 * attributes. Loaded in the backend and in the portal chatter.
 */
import { AttachmentList } from "@mail/core/common/attachment_list";
import { Message } from "@mail/core/common/message_model";
import { user } from "@web/core/user";
import { patch } from "@web/core/utils/patch";

export const PENDING_MODELS = ["mail.compose.message", "mail.scheduled.message"];

/** The ERP administrator (Settings). Portal users and the Construction Director are not. */
export function isErpAdministrator() {
    return user.isSystem === true;
}

patch(Message.prototype, {
    /** Editing and deleting a posted message: the administrator only. */
    get allowsEdition() {
        return isErpAdministrator() && super.allowsEdition;
    },
});

patch(AttachmentList.prototype, {
    showDelete(attachment) {
        if (!isErpAdministrator() && !this.env.inComposer && !PENDING_MODELS.includes(attachment.res_model)) {
            return false;
        }
        return super.showDelete(attachment);
    },
});
