/** @odoo-module **/

import { Component, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";

/** Shown to the person starting a recording: the notice everyone will be asked to accept. */
export class JakhRecordingStartDialog extends Component {
    static template = "jakh_meeting.RecordingStartDialog";
    static components = { Dialog };

    setup() {
        this.props = useProps({
            close: t.function([]),
            notice: t.object(),
            retentionDays: t.number().optional(0),
            confirm: t.function([]),
        });
        const lang = document.documentElement.getAttribute("lang") || "";
        this.state = proxy({ arabic: lang.startsWith("ar"), busy: false });
    }

    get noticeText() {
        return this.state.arabic ? this.props.notice.text_ar : this.props.notice.text_en;
    }

    get retentionText() {
        return _t("Recordings are kept for %(days)s days.", { days: this.props.retentionDays });
    }

    toggleLanguage() {
        this.state.arabic = !this.state.arabic;
    }

    async onConfirm() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.props.close();
        await this.props.confirm();
    }
}
