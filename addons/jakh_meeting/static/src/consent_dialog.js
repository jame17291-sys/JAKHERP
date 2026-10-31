/** @odoo-module **/

import { Component, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";

/**
 * Asked of every participant while a recording runs or is announced. It has no
 * close button: closing it any other way leaves the microphone and camera off,
 * and the recording banner opens it again.
 */
export class JakhRecordingConsentDialog extends Component {
    static template = "jakh_meeting.RecordingConsentDialog";
    static components = { Dialog };

    setup() {
        this.props = useProps({
            close: t.function([]),
            notice: t.object(),
            startedBy: t.string().optional(""),
            retentionDays: t.number().optional(0),
            agree: t.function([]),
            stay: t.function([]),
            leave: t.function([]),
        });
        const lang = document.documentElement.getAttribute("lang") || "";
        this.state = proxy({ arabic: lang.startsWith("ar"), busy: false });
    }

    get noticeText() {
        return this.state.arabic ? this.props.notice.text_ar : this.props.notice.text_en;
    }

    get startedByText() {
        return this.props.startedBy
            ? _t("%(name)s is recording this meeting.", { name: this.props.startedBy })
            : _t("This meeting is being recorded.");
    }

    get retentionText() {
        return _t("Recordings are kept for %(days)s days.", { days: this.props.retentionDays });
    }

    toggleLanguage() {
        this.state.arabic = !this.state.arabic;
    }

    async choose(callback) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        try {
            await callback();
        } finally {
            this.state.busy = false;
        }
        this.props.close();
    }
}
