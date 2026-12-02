/** @odoo-module **/

/**
 * Figures in a straight line (R44, owner 18 November 2026: "numbers are floating instead of being in a straight
 * line"). A list column the view marks class="o_list_number" holds a figure as text (CPI "0.8641" or "Not enough
 * data"); it is aligned like the native number columns: its header as well as its cells.
 */
import { patch } from "@web/core/utils/patch";
import { ListRenderer } from "@web/views/list/list_renderer";

export function jakhNumberColumn(column) {
    return column?.type === "field" && /(^|\s)o_list_number(\s|$)/.test(column.attrs?.class || "");
}

patch(ListRenderer.prototype, {
    isNumericColumn(column) {
        return super.isNumericColumn(column) || jakhNumberColumn(column);
    },
});
