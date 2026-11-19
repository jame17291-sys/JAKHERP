/** Opening a locked controlled record never changes its files (R44 fix, 18 November 2026).
 *
 * The chatter draws the first page of a PDF (or a video frame) and saves that preview on the file the first time
 * someone who may edit the record opens it. On a submitted revision, an approved material return or any other
 * locked controlled record, the server refuses every change to its files, so opening it showed "Files on locked
 * controlled records are immutable". The server marks those files `jakh_locked` (jakh_assurance/models/documents.py):
 * no preview is saved for them, and they show their file-type icon instead. The server still refuses the change.
 */
import { Attachment } from "@mail/core/common/attachment_model";
import { patch } from "@web/core/utils/patch";

patch(Attachment.prototype, {
    async setThumbnail() {
        if (this.jakh_locked) {
            return;
        }
        return super.setThumbnail(...arguments);
    },
});
