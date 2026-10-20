/** @odoo-module **/

import { DocumentSelector } from "@html_editor/main/media/media_dialog/document_selector";
import { ImageSelector } from "@html_editor/main/media/media_dialog/image_selector";
import { patch } from "@web/core/utils/patch";

// Load with the native editor bundle so other backend screens do not eagerly
// load the editor. These are examples, never attachment URLs or upload actions.
for (const [Selector, example] of [
    [ImageSelector, "https://example.com/image.png"],
    [DocumentSelector, "https://example.com/document.pdf"],
]) {
    patch(Selector.prototype, {
        setup() {
            super.setup(...arguments);
            this.urlPlaceholder = example;
        },
    });
}
