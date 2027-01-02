/** @odoo-module **/
/**
 * Registers beside a status panel fit the screen (R45 fix 4, owner decision 19 November 2026: "Fold the side panel").
 * The tender register needed sideways scrolling at about 1,000 px: 11 columns at JAKH's column minimums beside the
 * 220 px status panel. One shared rule for every register with a side panel:
 * - below 1,280 px the status panel starts folded to the engine's own narrow strip (it still shows the selection);
 * - the columns use tighter minimums (register_fit.scss: text 120 px and wrapping; money never cut);
 * - every column can be hidden from the column picker, except the record's name (the first column), its main status
 *   and its first and last money columns; when the list still does not fit, columns are hidden until it does: first
 *   the ones the view itself marks optional, then the others, then the money columns in between, the rightmost first.
 *   The column picker brings them back.
 * A person's own choice always wins and is remembered: the engine stores the panel's fold and the column picker's
 * choice, and neither is ever overridden or stored automatically. The left menu does not change; no column is frozen.
 */

import { onMounted, onPatched, useListener } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { patch } from "@web/core/utils/patch";
import { render } from "@web/owl2/utils";
import { SearchPanel } from "@web/search/search_panel/search_panel";
import { ListRenderer } from "@web/views/list/list_renderer";

export const FOLD_BELOW = 1280;

/** The panel starts folded on a narrower screen, unless the person chose (stored) or came back to the screen. */
export function startsFolded({ stored, imported, width }) {
    return stored === null && !imported && width < FOLD_BELOW;
}

const STATUS = /(^|_)(state|status|stage)(_id)?$/;

/**
 * Beside a side panel: the columns as the person may choose them. Kept (jakhKeep): the record's name (the first column
 * shown), its main status (the first status column), its first and last money columns (the amount and the net or
 * variance), and a column the view marks with the class jakh-keep-column (Min and Max of a replenishment rule). Every other column the view does not already mark optional becomes choosable, shown by default
 * (jakhChoosable); money columns between the first and the last are hidden last (jakhLast). New objects; the view
 * itself is unchanged.
 */
export function choosableColumns(columns, fields = {}, hidden = () => false) {
    const shown = columns.filter((column) => column.type === "field" && !hidden(column));
    const money = shown.filter((column) => fields[column.name]?.type === "monetary");
    const status = shown.find((column) => STATUS.test(column.name));
    const kept = new Set([shown[0], money[0], money.at(-1), status,
        ...shown.filter((column) => column.widget === "handle" || /\bjakh-keep-column\b/.test(column.className || ""))].filter(Boolean));
    return columns.map((column) => {
        if (!shown.includes(column)) {
            return column;
        }
        if (kept.has(column)) {
            return { ...column, jakhKeep: true };
        }
        const last = money.includes(column) ? { jakhLast: true } : {};
        return column.optional ? { ...column, ...last } : { ...column, optional: "show", jakhChoosable: true, ...last };
    });
}

/**
 * The column to hide next: a shown column that may be hidden and is not hidden already. First the view's own
 * optional columns, then the others, then the money columns between the first and the last, each time the rightmost
 * first. Kept columns are never hidden. Null when none is left.
 */
export function nextColumnToFold(columns, active, folded) {
    const shown = columns.filter((column) => column.optional && !column.jakhKeep && active[column.name]
        && !folded.has(column.name));
    const tiers = [
        shown.filter((column) => !column.jakhChoosable && !column.jakhLast),
        shown.filter((column) => !column.jakhLast),
        shown,
    ];
    const pool = tiers.find((tier) => tier.length) || [];
    return pool.length ? pool.at(-1).name : null;
}

patch(SearchPanel.prototype, {
    setup() {
        super.setup(...arguments);
        if (startsFolded({
            stored: browser.localStorage.getItem(this.keyExpandSidebar),
            imported: this.hasImportedState,
            width: window.innerWidth,
        })) {
            this.state.sidebarExpanded = false;
        }
    },
});

patch(ListRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        this.jakhFolded = new Set();
        const fit = () => this.jakhFitColumns();
        onMounted(fit);
        onPatched(fit);
        useListener(window, "resize", () => {
            if (this.jakhFolded.size) {
                this.jakhFolded = new Set();
                render(this);
            } else {
                fit();
            }
        });
    },

    /** Beside a side panel (not on a phone, not a list inside a form): every column but the kept ones is choosable. */
    get jakhBesidePanel() {
        return Boolean(this.env.searchModel?.display?.searchPanel) && !this.uiService?.isSmall;
    },

    processAllColumn(allColumns, list) {
        const columns = super.processAllColumn(...arguments);
        if (!this.jakhBesidePanel) {
            return columns;
        }
        return choosableColumns(columns, list.fields, (column) => this.evalColumnInvisible(column.column_invisible));
    },

    computeOptionalActiveFields() {
        const fields = super.computeOptionalActiveFields(...arguments);
        if (this.jakhFolded?.size && browser.localStorage.getItem(this.keyOptionalFields) === null) {
            for (const name of this.jakhFolded) {
                if (name in fields) {
                    fields[name] = false;
                }
            }
        }
        return fields;
    },

    /** Beside a status panel, without a personal column choice: hide one column per pass while the list overflows. */
    jakhFitColumns() {
        const root = this.rootRef?.();
        if (!root || !this.jakhBesidePanel || !root.closest(".o_component_with_search_panel")) {
            return;
        }
        if (browser.localStorage.getItem(this.keyOptionalFields) !== null) {
            return;
        }
        if (root.scrollWidth <= root.clientWidth + 1) {
            return;
        }
        const name = nextColumnToFold(this.allColumns, this.optionalActiveFields, this.jakhFolded);
        if (name) {
            this.jakhFolded.add(name);
            render(this);
        }
    },
});
