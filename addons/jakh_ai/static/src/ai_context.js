/** @odoo-module **/

import { onMounted, onWillUnmount } from "@odoo/owl";
import { user } from "@web/core/user";

/** What the AI review button reviews: the screen the person is looking at.
 *
 * Every view controller (ai_view_patches.js) and the JAKH client actions (ai_client_patches.js)
 * publish a getter when they are mounted and withdraw it when they are unmounted, so the last
 * published getter is always the current screen. The getter is called only when the button is
 * pressed, and returns only references (ids, domain, view type): the server reads the data itself,
 * as the person, and never trusts the browser for values. */

const screens = [];
export const aiEvents = new EventTarget();
export const MAX_SELECTED = 200;

export function publishScreen(owner, getter) {
    withdrawScreen(owner);
    screens.push({ owner, getter });
}

export function withdrawScreen(owner) {
    const index = screens.findIndex((item) => item.owner === owner);
    if (index >= 0) {
        screens.splice(index, 1);
    }
}

export function latestScreen() {
    return screens.length ? screens[screens.length - 1] : null;
}

/** A controller or client action publishes its screen while it is mounted (never inside a dialog). */
export function useJakhAiScreen(owner, getter) {
    if (owner.env?.inDialog) {
        return;
    }
    onMounted(() => publishScreen(owner, getter));
    onWillUnmount(() => withdrawScreen(owner));
}

/** A search facet as a reference: the screen's own filter and grouping labels, and only the field
 * name of a typed search (the searched text, often a person's name, is never sent). */
export function facetInfo(facet) {
    const type = String(facet?.type || "");
    if (type === "filter" || type === "groupBy") {
        return { type, values: (facet.values || []).slice(0, 10).map((value) => String(value)) };
    }
    if (type === "field") {
        return { type, title: String(facet.title || "") };
    }
    return { type: type || "other" };
}

function plainDomain(domain) {
    try {
        return JSON.parse(JSON.stringify(domain || []));
    } catch {
        return [];
    }
}

function companies() {
    return [...(user.context.allowed_company_ids || [])];
}

/** The screen of a window action view (form, list, kanban, pivot, graph, calendar, hierarchy, activity). */
export async function windowScreen(component) {
    const env = component.env || {};
    const config = env.config || {};
    const searchModel = env.searchModel;
    const root = component.model?.root;
    const viewType = config.viewType || component.props?.type || "";
    const context = component.props?.context || {};
    const screen = {
        v: 1,
        kind: "window",
        action_id: typeof config.actionId === "number" ? config.actionId : false,
        action_xmlid: config.actionXmlId || "",
        view_type: viewType,
        model: searchModel?.resModel || component.props?.resModel || "",
        domain: plainDomain(searchModel?.domain),
        group_by: [...(searchModel?.groupBy || [])],
        order_by: (searchModel?.orderBy || []).map((term) => ({ name: term.name, asc: term.asc !== false })),
        facets: (searchModel?.facets || []).slice(0, 20).map(facetInfo),
        context: {
            allowed_company_ids: companies(),
            ...(context.active_id ? { active_id: context.active_id } : {}),
            ...(Array.isArray(context.active_ids) ? { active_ids: context.active_ids.slice(0, MAX_SELECTED) } : {}),
            ...(context.active_model ? { active_model: context.active_model } : {}),
        },
        title: (config.getDisplayName && config.getDisplayName()) || "",
        breadcrumbs: (config.breadcrumbs || []).map((crumb) => crumb?.name).filter(Boolean),
    };
    if (viewType === "form") {
        screen.res_id = root?.resId || false;
        screen.dirty = Boolean(root && (root.isDirty ? await root.isDirty() : root.dirty));
        screen.title = root?.data?.display_name || screen.title;
    } else if (root?.selection?.length) {
        screen.selected_ids = root.selection.map((record) => record.resId).filter(Number.isInteger).slice(0, MAX_SELECTED);
    }
    return screen;
}

/** The screen of a client action (dashboard, approvals, home, guides, designers...). */
export function clientScreen(tag, params = {}, title = "") {
    return { v: 1, kind: "client", client_tag: String(tag || ""), params, title, context: { allowed_company_ids: companies() } };
}

/** Project overview reviews the saved project, validated again by the server. */
export function projectWorkspaceScreen(projectId) {
    return { v: 1, kind: "window", model: "project.project", view_type: "form",
        res_id: Number.isInteger(projectId) && projectId > 0 ? projectId : false,
        selected_ids: [], domain: [], dirty: false,
        context: { allowed_company_ids: companies() } };
}

/** The current screen: the last published one, else the current client action's tag. */
export async function currentScreen(actionService) {
    const published = latestScreen();
    if (published) {
        const screen = await published.getter();
        if (screen) {
            return screen;
        }
    }
    const action = actionService?.currentController?.action;
    if (action && action.type === "ir.actions.client") {
        return clientScreen(action.tag, {}, action.name || "");
    }
    return null;
}

/** ui_state() once per page: the panel and the button share it. */
let uiState = null;
export function loadUiState(orm, { refresh = false } = {}) {
    if (!uiState || refresh) {
        uiState = orm.call("jakh.ai.review", "ui_state", []).catch(() => ({ mode: "off", reason: "unavailable" }));
    }
    return uiState;
}
