/** @odoo-module **/
/**
 * Search panel (R45, 18 November 2026). The owner: the drop-down under the search bar "is as is from Odoo, study it
 * carefully, enhance it based on what makes sense". The native panel keeps its search model, filters, domains,
 * context, facets and URL state; this file only presents them better:
 * - three clear sections with a one-line hint: Filters, Group by, Saved views;
 * - active filters at the top with "Clear all"; a "Find" box that narrows all three sections (Arabic-aware);
 * - quick dates (This month, Last 12 months, This year) on the view's own date filter: the native relative date
 *   filter, plus a "Last 12 months" option worked out by the server on the day the search runs;
 * - filters under headings (Type, Status, Ownership, Dates, Activities) instead of bare separators;
 * - group by: the view's suggestions first (current grouping order numbered), then every other field, most useful
 *   first, searchable;
 * - Favorites become Saved views (the engine's ir.filters): save, share with my team or everyone, open by default
 *   (only views kept for yourself, so nobody else's screen changes), mine and shared with me listed apart.
 * Access is unchanged: a saved view stores a search, never data, and each person still sees only their records.
 */

import { Component, onMounted, proxy, signal, t, useProps } from "@odoo/owl";
import { hasTouch } from "@web/core/browser/feature_detection";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { rpcBus } from "@web/core/network/rpc";
import { MultiRecordSelector } from "@web/core/record_selectors/multi_record_selector";
import { condition, connector } from "@web/core/tree_editor/condition_tree";
import { domainFromTree } from "@web/core/tree_editor/domain_from_tree";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { CustomFavoriteItem } from "@web/search/custom_favorite_item/custom_favorite_item";
import { SearchBarMenu } from "@web/search/search_bar_menu/search_bar_menu";
import { SearchModel } from "@web/search/search_model";
import {
    fallbackDateFields,
    groupFilterItems,
    matchesQuery,
    quickDateBounds,
    quickDateDomain,
    rankGroupableFields,
    sharingOf,
    splitSavedViews,
    teamUserIds,
} from "@jakh_branding/search_menu_logic";

const { DateTime } = luxon;

export const LAST_12_MONTHS = "jakh_last_12_months";
const OTHER_FIELDS_SHOWN = 6;

const HEADINGS = {
    type: _t("Type"),
    status: _t("Status"),
    ownership: _t("Ownership"),
    dates: _t("Dates"),
    activities: _t("Activities"),
    other: _t("Other filters"),
};
const QUICK_DATE_LABELS = {
    this_month: _t("This month"),
    [LAST_12_MONTHS]: _t("Last 12 months"),
    this_year: _t("This year"),
};

// ---------------------------------------------------------------------------------------------------------------
// Search model: a "Last 12 months" relative date option, and saved views shared with chosen colleagues.
// ---------------------------------------------------------------------------------------------------------------

patch(SearchModel.prototype, {
    _createGroupOfSearchItems(pregroup) {
        super._createGroupOfSearchItems(...arguments);
        for (const item of Object.values(this.searchItems)) {
            if (item.type === "relativeFilter" && !item.options.some((option) => option.id === LAST_12_MONTHS)) {
                item.options = [...item.options, { id: LAST_12_MONTHS, description: _t("Last 12 months"), granularity: "month" }];
            }
        }
    },

    _getRelativeFilterDomain(searchItem, optionId, offset) {
        if (optionId !== LAST_12_MONTHS) {
            return super._getRelativeFilterDomain(...arguments);
        }
        const [lower, upper] = quickDateBounds(LAST_12_MONTHS, offset || 0);
        const { fieldName, endFieldName } = searchItem;
        if (endFieldName) {
            // Same overlap rule as the engine's own two-field date filters.
            return domainFromTree(connector("&", [
                condition(fieldName, "<", upper),
                connector("|", [
                    condition(endFieldName, ">=", lower),
                    connector("&", [condition(endFieldName, "=", false), condition(fieldName, ">=", lower)]),
                ]),
            ]));
        }
        return domainFromTree(connector("&", [condition(fieldName, ">=", lower), condition(fieldName, "<", upper)]));
    },

    _getFacetValues(searchItem, activeItem) {
        if (searchItem.type === "relativeFilter" && activeItem.optionId === LAST_12_MONTHS) {
            return [`${searchItem.description}: ${jakhTwelveMonthsLabel(this.referenceMoment, activeItem.offset || 0)}`];
        }
        return super._getFacetValues(...arguments);
    },

    _getIrFilterDescription(params = {}) {
        const description = super._getIrFilterDescription(...arguments);
        if (params.jakhUserIds?.length) {
            description.preFavorite.userIds = [...params.jakhUserIds];
            description.irFilter.user_ids = [...params.jakhUserIds];
        }
        return description;
    },
});

/** "Last 12 months" today; once moved with the facet arrows, the dates it covers ("19 Nov 2024 – 18 Nov 2025"). */
export function jakhTwelveMonthsLabel(referenceMoment, offset) {
    if (!offset) {
        return QUICK_DATE_LABELS[LAST_12_MONTHS].toString();
    }
    const end = referenceMoment.plus({ months: 12 * offset });
    const start = end.minus({ months: 12 }).plus({ days: 1 });
    return `${start.toLocaleString(DateTime.DATE_MED)} – ${end.toLocaleString(DateTime.DATE_MED)}`;
}

// ---------------------------------------------------------------------------------------------------------------
// The panel's "Find" box: opens with the panel. Clicking the search box of a list opens the panel too, and the words typed
// next are a search of the records, so the search box keeps the focus. Until January 2027 "Find" took it: a name or a
// number typed in the search box of any list found nothing, and Enter opened "Build a filter".
// Opened any other way, "Find" is focused (not on touch screens, where it would raise the keyboard).
// ---------------------------------------------------------------------------------------------------------------

export class JakhSearchMenuFind extends Component {
    static template = "jakh_branding.SearchMenuFind";
    props = useProps({
        value: t.string(),
        onInput: t.function(),
        onOpened: t.function(),
    });
    input = signal.ref();

    setup() {
        onMounted(() => {
            this.props.onOpened();
            if (!hasTouch() && !document.activeElement?.classList.contains("o_searchview_input")) {
                this.input()?.focus();
            }
        });
    }

    onKeydown(ev) {
        if (ev.key === "Escape" && this.props.value) {
            // First Escape clears the words; the next one closes the panel.
            ev.preventDefault();
            ev.stopPropagation();
            this.props.onInput("");
        } else if (ev.key === "Enter" && this.props.value) {
            // Enter picks the first thing that matches, like a command palette.
            ev.preventDefault();
            ev.stopPropagation();
            const panel = ev.target.closest(".jakh_search_menu");
            const first = panel?.querySelector(".jakh_sm_columns .o-navigable:not(input):not(select):not(.jakh_sm_action):not(.jakh_sm_save)");
            first?.click();
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------
// "Save this view" dialog.
// ---------------------------------------------------------------------------------------------------------------

export class JakhSaveViewDialog extends Component {
    static template = "jakh_branding.SaveViewDialog";
    static components = { Dialog, MultiRecordSelector };
    props = useProps({
        close: t.function(),
        defaultName: t.string().optional(""),
        onSave: t.function(),
    });
    nameInput = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.state = proxy({
            name: this.props.defaultName || "",
            share: "me",
            teamIds: [],
            teamLoaded: false,
            teamMessage: "",
            isDefault: false,
            error: "",
            saving: false,
        });
        onMounted(() => this.nameInput()?.select());
    }

    get userDomain() {
        return [["share", "=", false]];
    }

    async chooseShare(share) {
        this.state.share = share;
        this.state.error = "";
        if (share !== "me") {
            this.state.isDefault = false;
        }
        if (share === "team" && !this.state.teamLoaded) {
            this.state.teamLoaded = true;
            this.state.teamIds = await this.loadTeam();
            this.state.teamMessage = this.state.teamIds.length
                ? ""
                : _t("No colleagues were found in your department. Add the people to share with below.");
        }
    }

    /** My department, my manager and the people I lead, read with my own access (the public employee directory). */
    async loadTeam() {
        try {
            const mine = await this.orm.searchRead("hr.employee.public", [["user_id", "=", user.userId]],
                ["department_id", "parent_id"], { limit: 5 });
            if (!mine.length) {
                return [];
            }
            const departments = mine.map((e) => e.department_id?.[0] ?? e.department_id).filter(Boolean);
            const managers = mine.map((e) => e.parent_id?.[0] ?? e.parent_id).filter(Boolean);
            const domain = ["&", ["user_id", "!=", false], "|", "|",
                ["department_id", "in", departments.length ? departments : [0]],
                ["parent_id", "in", mine.map((e) => e.id)],
                ["id", "in", managers.length ? managers : [0]]];
            const colleagues = await this.orm.searchRead("hr.employee.public", domain, ["user_id"], { limit: 60 });
            return teamUserIds(user.userId, colleagues.map((e) => e.user_id?.[0] ?? e.user_id)).filter((id) => id !== user.userId);
        } catch {
            // No employee directory (or no access to it): the person picks colleagues by hand.
            return [];
        }
    }

    updateTeam(ids) {
        this.state.teamIds = ids.filter((id) => id !== user.userId);
        this.state.error = "";
    }

    async save() {
        const name = this.state.name.trim();
        if (!name) {
            this.state.error = _t("Give the view a name, for example “Overdue this month”.");
            this.nameInput()?.focus();
            return;
        }
        if (this.state.share === "team" && !this.state.teamIds.length) {
            this.state.error = _t("Add at least one colleague, or choose “Only me”.");
            return;
        }
        this.state.saving = true;
        try {
            await this.props.onSave({
                name,
                share: this.state.share,
                userIds: this.state.share === "team" ? teamUserIds(user.userId, this.state.teamIds) : null,
                isDefault: this.state.share === "me" && this.state.isDefault,
            });
            this.props.close();
        } finally {
            this.state.saving = false;
        }
    }

    onNameKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.save();
        }
    }
}

/** My other private views that open by default stop doing so (one default per screen). */
export async function clearOtherDefaults(searchModel, orm, keepServerSideId) {
    const others = Object.values(searchModel.searchItems).filter((item) => item.type === "favorite"
        && item.isDefault && (item.userIds || []).length === 1 && item.serverSideId !== keepServerSideId);
    if (others.length) {
        await orm.write("ir.filters", others.map((item) => item.serverSideId), { is_default: false });
        for (const item of others) {
            delete item.isDefault;
        }
    }
}

/** "Save this view": the current search saved as an ir.filters record, for me, my team or everyone. */
export function openSaveViewDialog({ searchModel, config, dialog, notification, orm }) {
    dialog.add(JakhSaveViewDialog, {
        defaultName: config.getDisplayName?.() || "",
        onSave: async ({ name, share, userIds, isDefault }) => {
            const serverSideId = await searchModel.createNewFavorite({
                description: name,
                isDefault,
                isShared: share === "everyone",
                embeddedActionId: config.currentEmbeddedActionId || false,
                jakhUserIds: userIds,
            });
            if (isDefault) {
                await clearOtherDefaults(searchModel, orm, serverSideId);
            }
            const message = {
                me: _t("“%s” is saved in your Saved views.", name),
                team: _t("“%s” is saved and shared with your team.", name),
                everyone: _t("“%s” is saved and shared with everyone.", name),
            }[share];
            notification.add(message, { type: "success" });
        },
    });
}

// ---------------------------------------------------------------------------------------------------------------
// The panel itself.
// ---------------------------------------------------------------------------------------------------------------

patch(SearchBarMenu, { components: { ...SearchBarMenu.components, JakhSearchMenuFind } });

patch(SearchBarMenu.prototype, {
    setup() {
        super.setup(...arguments);
        this.jakhOrm = useService("orm");
        this.jakh = proxy({ query: "", dateKey: null, mineIds: [], allFields: false, ownersLoaded: false });
    },

    // ----- shared ------------------------------------------------------------------------------------------------

    get jakhQuery() {
        return this.jakh.query;
    },

    jakhSetQuery(value) {
        this.jakh.query = value;
    },

    jakhClose() {
        this.props.dropdownState?.close?.();
    },

    async jakhOnOpened() {
        // Each opening starts with an empty "Find" box and the short field list.
        this.jakh.query = "";
        this.jakh.allFields = false;
        // Which shared views did I create? ir.filters keeps only its users, so ask once per panel opening.
        const shared = this.env.searchModel.getSearchItems((i) => i.type === "favorite" && i.serverSideId
            && (i.userIds || []).length !== 1);
        if (!shared.length) {
            return;
        }
        try {
            const mine = await this.jakhOrm.searchRead("ir.filters",
                [["id", "in", shared.map((i) => i.serverSideId)], ["create_uid", "=", user.userId]], ["id"]);
            this.jakh.mineIds = mine.map((r) => r.id);
        } catch {
            this.jakh.mineIds = [];
        }
    },

    // ----- active filters ----------------------------------------------------------------------------------------

    get jakhFacets() {
        return this.env.searchModel.facets.map((facet) => {
            const values = facet.values.join(` ${facet.separator} `);
            return {
                facet,
                key: `${facet.groupId}-${facet.type}`,
                icon: facet.icon || (facet.type === "field" ? "search" : "filter_alt"),
                label: facet.type === "field" && facet.title ? `${facet.title}: ${values}` : values,
                kind: facet.type,
            };
        });
    },

    jakhRemoveFacet(facet) {
        this.env.searchModel.deactivateGroup(facet.groupId);
    },

    jakhClearAll() {
        const searchModel = this.env.searchModel;
        searchModel.blockNotification = true;
        for (const facet of searchModel.facets) {
            searchModel.deactivateGroup(facet.groupId);
        }
        searchModel.blockNotification = false;
        searchModel._notify();
    },

    // ----- filters -----------------------------------------------------------------------------------------------

    jakhItemMatches(item) {
        const query = this.jakh.query;
        if (!query) return true;
        if (matchesQuery(item.description, query)) return true;
        return (item.options || []).some((option) => matchesQuery(option.description, query));
    },

    get jakhFilterSections() {
        const fields = this.env.searchModel.searchViewFields;
        const items = this.displayedFilterItems.filter((item) => this.jakhItemMatches(item));
        return groupFilterItems(items, fields).map((section) => ({ ...section, label: HEADINGS[section.key] }));
    },

    get jakhDateChoices() {
        const native = this.displayedFilterItems
            .filter((item) => item.type === "dateFilter" && item.relativeItem)
            .map((item) => ({ key: `item-${item.id}`, label: item.description, item }));
        if (native.length) {
            return native;
        }
        const fields = this.env.searchModel.searchViewFields;
        return fallbackDateFields(fields).map((name) => ({ key: `field-${name}`, label: fields[name].string, fieldName: name }));
    },

    get jakhDateChoice() {
        const choices = this.jakhDateChoices;
        if (!choices.length) return null;
        const chosen = choices.find((choice) => choice.key === this.jakh.dateKey);
        if (chosen) return chosen;
        // Follow a date filter that is already in use, otherwise the view's first one.
        return choices.find((choice) => choice.item && this.hasActiveOption(choice.item, choice.item.relativeItem)) || choices[0];
    },

    jakhFallbackItem(fieldName, period) {
        return Object.values(this.env.searchModel.searchItems)
            .find((item) => item.jakhQuickDate === `${fieldName}:${period}`);
    },

    get jakhQuickDates() {
        const choice = this.jakhDateChoice;
        if (!choice) return [];
        const activeIds = new Set(this.env.searchModel.query.map((q) => `${q.searchItemId}:${q.optionId || ""}`));
        return ["this_month", LAST_12_MONTHS, "this_year"].map((period) => {
            let active = false;
            if (choice.item) {
                active = activeIds.has(`${choice.item.relativeItem.id}:${period}`);
            } else {
                const item = this.jakhFallbackItem(choice.fieldName, period);
                active = Boolean(item && activeIds.has(`${item.id}:`));
            }
            return { period, label: QUICK_DATE_LABELS[period], active };
        });
    },

    jakhChooseDate(key) {
        this.jakh.dateKey = key;
    },

    jakhToggleQuickDate(period) {
        const choice = this.jakhDateChoice;
        const searchModel = this.env.searchModel;
        if (!choice) return;
        if (choice.item) {
            searchModel.toggleRelativeFilter(choice.item.relativeItem.id, period);
            return;
        }
        // No date filter in this view: a filter on its main date field, worked out on the day the search runs.
        const existing = this.jakhFallbackItem(choice.fieldName, period);
        const isActive = existing && searchModel.query.some((q) => q.searchItemId === existing.id);
        searchModel.blockNotification = true;
        for (const other of ["this_month", LAST_12_MONTHS, "this_year"]) {
            const item = this.jakhFallbackItem(choice.fieldName, other);
            if (item && searchModel.query.some((q) => q.searchItemId === item.id)) {
                searchModel.deactivateGroup(item.groupId);
            }
        }
        searchModel.blockNotification = false;
        if (isActive) {
            searchModel._notify();
        } else if (existing) {
            searchModel.toggleSearchItem(existing.id);
        } else {
            const field = searchModel.searchViewFields[choice.fieldName];
            searchModel.createNewFilters([{
                description: `${field.string}: ${QUICK_DATE_LABELS[period]}`,
                domain: quickDateDomain(choice.fieldName, period),
                jakhQuickDate: `${choice.fieldName}:${period}`,
            }]);
        }
    },

    // ----- group by ----------------------------------------------------------------------------------------------

    get jakhGroupByOrder() {
        const order = new Map();
        this.env.searchModel.groupBy.forEach((spec, index) => {
            const name = spec.split(":")[0];
            if (!order.has(name)) order.set(name, index + 1);
        });
        return order;
    },

    get jakhGroupBySuggested() {
        const order = this.jakhGroupByOrder;
        return this.groupByItems
            .filter((item) => this.jakhItemMatches(item))
            .map((item) => ({ item, position: item.isActive && order.size > 1 ? order.get(item.fieldName) : null }));
    },

    get jakhOtherFields() {
        const offered = new Set(this.groupByItems.map((item) => item.fieldName));
        const options = { offeredLabels: this.groupByItems.map((item) => String(item.description || "")), lang: user.lang };
        const all = rankGroupableFields(this.fields, offered, options);
        if (this.jakh.query) {
            return { fields: all.filter((field) => matchesQuery(field.string, this.jakh.query)), more: 0 };
        }
        if (this.jakh.allFields || all.length <= OTHER_FIELDS_SHOWN + 2) {
            return { fields: all, more: 0 };
        }
        // Closed: the most useful few, A to Z; "Show all fields" then lists every one A to Z.
        const short = rankGroupableFields(this.fields, offered, { ...options, limit: OTHER_FIELDS_SHOWN });
        return { fields: short, more: all.length - short.length };
    },

    jakhMoreFieldsLabel(count) {
        return _t("Show all fields (%s more)", count);
    },

    jakhShowAllFields() {
        this.jakh.allFields = true;
    },

    // ----- saved views -------------------------------------------------------------------------------------------

    get jakhSavedViews() {
        const favorites = this.env.searchModel
            .getSearchItems((item) => item.type === "favorite")
            .filter((item) => !this.jakh.query || matchesQuery(item.description, this.jakh.query));
        const { mine, shared } = splitSavedViews(favorites, new Set(this.jakh.mineIds));
        const describe = (item) => ({ item, sharing: sharingOf(item), people: Math.max(0, (item.userIds || []).length - 1) });
        return { mine: mine.map(describe), shared: shared.map(describe), total: favorites.length };
    },

    get jakhRegistryItems() {
        return this.otherItems.filter((item) => item.Component !== CustomFavoriteItem);
    },

    jakhSavedViewTitle(item) {
        return item.isInvalid ? _t("This view no longer fits this screen, so it is switched off.") : item.description;
    },

    jakhDefaultLabel(item) {
        return item.isDefault
            ? _t("Stop opening this screen with this view")
            : _t("Open this screen with this view (for you only)");
    },

    jakhSharingLabel(entry) {
        if (entry.sharing === "everyone") return _t("Everyone");
        if (entry.sharing === "team") return _t("Team · %s", entry.people + 1);
        return "";
    },

    jakhOpenSaveDialog() {
        this.jakhClose();
        openSaveViewDialog({
            searchModel: this.env.searchModel,
            config: this.env.config,
            dialog: this.dialogService,
            notification: this.notificationService,
            orm: this.jakhOrm,
        });
    },

    async jakhToggleDefault(entry) {
        const searchModel = this.env.searchModel;
        const item = searchModel.searchItems[entry.item.id];
        const value = !item.isDefault;
        if (value) {
            await clearOtherDefaults(searchModel, this.jakhOrm, item.serverSideId);
        }
        await this.jakhOrm.write("ir.filters", [item.serverSideId], { is_default: value });
        if (value) {
            item.isDefault = true;
        } else {
            delete item.isDefault;
        }
        rpcBus.trigger("CLEAR-CACHES", "get_views");
        this.notificationService.add(value
            ? _t("“%s” now opens by default on this screen (for you only).", item.description)
            : _t("“%s” no longer opens by default.", item.description), { type: "success" });
        searchModel.trigger("update");
    },
});
