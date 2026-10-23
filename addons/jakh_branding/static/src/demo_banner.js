/** @odoo-module **/

import { Component } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { session } from "@web/session";
import { WebClient } from "@web/webclient/webclient";

/** Demo accounts for leads: every page says the data is a sample, erased every night. */
export class JakhDemoNotice extends Component {
    static template = "jakh_branding.DemoNotice";

    get shown() {
        return Boolean(session.jakh_demo_notice);
    }
}

patch(WebClient, {
    components: { ...WebClient.components, JakhDemoNotice },
});
