/** @odoo-module **/
import { Component, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { imageUrl } from "@web/core/utils/urls";
import { _t } from "@web/core/l10n/translation";

/** Directory-only display. Failed images fall back once, with no retries or extra reads. */
export class EmployeeAvatar extends Component {
    static template = "jakh_resources.EmployeeAvatar";
    props = useProps(standardFieldProps);
    state = proxy({ failedURL: null });
    get label() { return this.props.record.data.name || _t("Employee"); }
    get initials() { return this.label.trim().split(/\s+/u).slice(0, 2).map(word => [...word][0] || "").join(""); }
    get url() {
        const record = this.props.record;
        return record.resId && record.data[this.props.name] ? imageUrl(record.resModel, record.resId, this.props.name) : null;
    }
    get showPhoto() { return this.url && this.state.failedURL !== this.url; }
    imageFailed() { this.state.failedURL = this.url; }
}
registry.category("fields").add("jakh_employee_avatar", { component: EmployeeAvatar, supportedTypes: ["binary"] });
