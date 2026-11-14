import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/** Keep the native form and server validation; show only the chosen response's fields. */
export class SupplierResponse extends Interaction {
    static selector = ".o_jakh_supplier_response";
    dynamicContent = { "select[name='kind']": { "t-on-change": this.updateFields } };

    start() {
        this.updateFields();
    }

    updateFields() {
        const kind = this.el.querySelector("[name='kind']").value;
        for (const section of this.el.querySelectorAll("[data-response-kind]")) {
            const visible = section.dataset.responseKind.split(" ").includes(kind);
            section.hidden = !visible;
            for (const input of section.querySelectorAll("input, select, textarea")) {
                input.disabled = !visible;
            }
        }
        const corrections = this.el.querySelector("[name='previous_id']");
        let available = false;
        for (const option of corrections.options) {
            if (!option.value) continue;
            option.hidden = option.dataset.kind !== kind;
            option.disabled = option.hidden;
            available ||= !option.hidden;
        }
        if (corrections.selectedOptions[0]?.disabled) corrections.value = "";
        this.el.querySelector("[data-response-corrections]").hidden = !available;
        corrections.disabled = !available;
    }
}

registry.category("public.interactions").add("jakh_portal.supplier_response", SupplierResponse);
