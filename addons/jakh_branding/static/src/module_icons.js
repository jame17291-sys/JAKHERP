/** @odoo-module **/

import { Thread } from "@mail/core/common/thread_model";
import { patch } from "@web/core/utils/patch";
import { jakhModuleIcon } from "@jakh_branding/app_icons";

// Discuss shows a record thread's addon icon as its avatar: show the JAKH icon instead
// of the vendor artwork. Channel, partner and default avatars are unchanged.
patch(Thread.prototype, {
    get avatarUrl() {
        return jakhModuleIcon(super.avatarUrl);
    },
});
