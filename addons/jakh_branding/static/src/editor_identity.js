/** @odoo-module **/

import { markup } from "@odoo/owl";
import { ImageCrop } from "@html_editor/main/media/image_crop";
import { _t, appTranslateFn } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";

patch(ImageCrop.prototype, {
    setup() {
        super.setup();
        const notification = this.notification;
        // Adapt only this component's known presentation warning. The native
        // cropper, external-image guard and other notifications remain intact.
        this.notification = {
            ...notification,
            add(message, ...args) {
                if (String(message) === String(appTranslateFn(
                    "This type of image is not supported for cropping.<br/>If you want to crop it, please first download it from the original source and upload it in Odoo.",
                    "html_editor"
                ))) {
                    message = markup(_t("This type of image is not supported for cropping.<br/>If you want to crop it, please first download it from the original source and upload it in JAKH ERP."));
                }
                return notification.add(message, ...args);
            },
        };
    },
});
