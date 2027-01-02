/** @odoo-module **/

/**
 * Navigation helpers shared by the home screen, area pages, sidebar and dashboard. They read
 * the native, permission-filtered menu tree only: no synthetic menus, actions or access.
 * Related native apps share functional areas; all trees remain permission-filtered.
 */

// Icons from the native Material Symbols subset, by root or section menu XML ID.
export const MENU_ICONS = Object.freeze({
    "jakh_core.menu_construction": "home",
    "jakh_core.menu_dashboard": "speed",
    "jakh_core.menu_activities": "inbox",
    "jakh_core.menu_guides": "lightbulb",
    "jakh_estimate.menu_estimates": "calculate",
    "crm.crm_menu_root": "handshake",
    "sale.sale_menu_root": "sell",
    "jakh_core.menu_area_sales": "handshake",
    "jakh_core.menu_area_people": "badge",
    "jakh_core.menu_area_productivity": "apps",
    "jakh_core.menu_area_projects": "account_tree",
    "project.menu_main_pm": "assignment",
    "jakh_core.menu_wbs": "account_tree",
    "jakh_operations.menu_area_commercial": "contract",
    "jakh_core.menu_area_procurement": "shopping_cart",
    "purchase.menu_purchase_root": "receipt_long",
    "jakh_operations.menu_area_subcontracts": "group",
    "jakh_core.menu_area_stores": "inventory_2",
    "stock.menu_stock_root": "package_2",
    "jakh_operations.menu_area_plant": "manufacturing",
    "maintenance.menu_maintenance_title": "build",
    "fleet.menu_root": "local_shipping",
    "jakh_core.menu_assurance": "checklist",
    "account.menu_finance": "account_balance",
    "hr.menu_hr_root": "badge",
    "hr_holidays.menu_hr_holidays_root": "event_busy",
    "hr_attendance.menu_hr_attendance_root": "schedule",
    "hr_timesheet.timesheet_menu_root": "timer",
    "contacts.menu_contacts": "contact_page",
    "mail.menu_root_discuss": "forum",
    "calendar.mail_menu_calendar": "calendar_today",
    "project_todo.menu_todo_todos": "task",
    "jakh_core.menu_reports": "bar_chart",
    "jakh_designer.menu_area_studio": "design_services",
    "jakh_designer.menu_custom_screens": "widgets",
    "jakh_core.menu_administration": "settings",
    "jakh_core.menu_users_access": "security",
    "spreadsheet_dashboard.spreadsheet_dashboard_menu_root": "pie_chart",
    "jakh_core.menu_my_activities": "event_available",
    "jakh_core.menu_approval_delegations": "swap_horiz",
    "jakh_estimate.menu_tender_register": "gavel",
    "jakh_estimate.menu_boq_intake": "upload",
    "jakh_estimate.menu_boq_estimates": "calculate",
    "jakh_operations.menu_project_contracts": "contract",
    "jakh_operations.menu_change_events": "history",
    "jakh_operations.menu_variations": "swap_horiz",
    "jakh_operations.menu_claims": "gavel",
    "jakh_operations.menu_payment_certificates": "receipt_long",
    "jakh_operations.menu_contract_cash_documents": "payments",
    "jakh_operations.menu_bank_guarantees": "verified",
    "jakh_operations.menu_project_final_accounts": "flag",
    "jakh_operations.menu_purchase_requests": "list_alt",
    "jakh_operations.menu_material_requests": "inventory_2",
    "jakh_operations.menu_material_returns": "undo",
    "jakh_operations.menu_project_stock": "inventory_2",
    "jakh_operations.menu_project_stock_releases": "swap_horiz",
    "jakh_operations.menu_site_receipts": "local_shipping",
    "jakh_operations.menu_plant_register": "manufacturing",
    "jakh_operations.menu_resource_assignments": "event_available",
    "jakh_operations.menu_site_diaries": "book",
    "jakh_operations.menu_schedule_progress": "view_timeline",
    "jakh_operations.menu_actual_feeds": "payments",
    "jakh_operations.menu_ses": "checklist",
    "jakh_operations.menu_subcontract_amendments": "edit_square",
    "jakh_operations.menu_service_reversals": "undo",
    "jakh_operations.menu_subcontract_finance": "account_balance",
    "jakh_portal.menu_applications": "inbox",
    "jakh_portal.menu_area_contract_administration": "forum",
    "jakh_portal.menu_rfis": "list_alt",
    "jakh_portal.menu_submittals": "upload",
    "jakh_portal.menu_ball_in_court": "schedule",
    "jakh_portal.menu_client_responses": "inbox",
    "jakh_portal.menu_project_parties": "group",
    "jakh_workflow.menu_project_onboarding": "rocket_launch",
    "mrp.menu_mrp_root": "factory",
    "mrp.mrp_planning_menu_root": "view_timeline",
    "mrp.menu_mrp_bom": "design_services",
    "jakh_manufacturing.menu_orders": "list_alt",
    "jakh_manufacturing.menu_workshop": "manufacturing",
    "jakh_manufacturing.menu_quality": "verified",
    "jakh_manufacturing.menu_curing_tools": "timer",
    "jakh_manufacturing.menu_scrap": "recycling",
    "jakh_manufacturing.menu_cost_section": "payments",
});
const PREFIX_ICONS = [
    ["crm.", "handshake"], ["sale.", "sell"], ["project.", "assignment"], ["purchase.", "shopping_cart"],
    ["stock.", "inventory_2"], ["account.", "account_balance"], ["jakh_estimate.", "calculate"],
    ["jakh_assurance.", "checklist"], ["maintenance.", "build"], ["fleet.", "local_shipping"], ["hr", "badge"],
];

/**
 * What a native menu is for, read from its XML ID (18 December 2026): Procurement listed Vendors, Products,
 * Reporting and Configuration all with the shopping cart of their module, so the eye could not tell them apart.
 */
const KEYWORD_ICONS = [
    [/(^|_)(config|configuration|settings?)(_|$)/, "settings"],
    [/(^|_)(report|reports|reporting|analysis)(_|$)/, "bar_chart"],
    [/(^|_)(supplier|vendor|vendors|customer|customers)(_|$)/, "group"],
    [/(^|_)(product|products|product_template)(_|$)/, "widgets"],
];

/** Icon name for a menu: by XML ID, then what the menu is for, then by module, then folder/page. */
export function iconForMenu(menu) {
    const xmlid = menu?.xmlid || "";
    if (MENU_ICONS[xmlid]) return MENU_ICONS[xmlid];
    const local = xmlid.includes(".") ? xmlid.split(".").pop() : "";
    for (const [pattern, icon] of KEYWORD_ICONS) {
        if (local && !xmlid.startsWith("jakh_") && pattern.test(local)) return icon;
    }
    for (const [prefix, icon] of PREFIX_ICONS) {
        if (xmlid.startsWith(prefix)) return icon;
    }
    return menu?.childrenTree?.length ? "folder" : "description";
}

/**
 * App rows of the native menu search (Ctrl+K, "/") with the home screen's icons. Natively a row
 * shows the app's uploaded image, or the same placeholder box for every app without one. Rows
 * match apps by label; a label two apps share keeps its native image.
 */
export function withAppIcons(commands, apps) {
    const byLabel = new Map();
    for (const app of apps) {
        byLabel.set(app.name, byLabel.has(app.name) ? null : app);
    }
    return commands.map((command) => {
        const app = command.category === "apps" && byLabel.get(command.name);
        if (!app) return command;
        return {
            ...command,
            className: [command.className, "jakh-command-app"].filter(Boolean).join(" "),
            props: { webIcon: { icon: iconForMenu(app), color: "inherit" } },
        };
    });
}

/** Every app (root menu) the user can open, as native trees, in home-screen order. */
export function getModuleEntries(menuService) {
    const entries = [];
    const seen = new Set();
    for (const app of menuService.getApps()) {
        if (seen.has(app.id)) continue;
        seen.add(app.id);
        const tree = menuService.getMenuAsTree(app.id);
        if (tree.actionID || getFirstActionMenu(tree)) {
            entries.push(tree);
        }
    }
    return entries;
}

/** The sections of one app (its children), or every app when none is given. */
export function getSectionEntries(menuService, appId) {
    if (!appId) return getModuleEntries(menuService);
    return menuService.getMenuAsTree(appId)?.childrenTree || [];
}

/** The pages under one section of an area landing page, its sub-headings flattened.
 * A page reached under two sub-headings (the same action) is listed once (demo walkthrough, 17 November
 * 2026: "Customers" and "Products" twice under Sales & Quotations). */
export function getAreaLinks(section) {
    const seen = new Set();
    const links = [];
    const walk = (menu) => {
        for (const child of menu.childrenTree || []) {
            if (child.childrenTree?.length) {
                walk(child);
            } else if (child.actionID && !seen.has(String(child.actionID))) {
                seen.add(String(child.actionID));
                links.push(child);
            }
        }
    };
    walk(section);
    return links;
}

/** Two different pages with the same name (the product list and the products report) are told apart:
 * the first keeps its name, each later one shows the sub-heading it sits under ("Products · Reporting"),
 * so a flattened list never shows one name twice without telling them apart. */
export function getAreaLinkHints(section, links) {
    const headings = new Map();
    const walk = (menu, heading) => {
        for (const child of menu.childrenTree || []) {
            if (child.childrenTree?.length) {
                walk(child, child);
            } else if (heading && !headings.has(child.id)) {
                headings.set(child.id, heading.name);
            }
        }
    };
    walk(section, null);
    const seen = new Set();
    const later = links.filter((link) => {
        const repeated = seen.has(link.name);
        seen.add(link.name);
        return repeated && headings.has(link.id);
    });
    return new Map(later.map((link) => [link.id, headings.get(link.id)]));
}

export function getFirstActionMenu(menu) {
    if (menu.actionID) return menu;
    for (const child of menu.childrenTree || []) {
        const actionMenu = getFirstActionMenu(child);
        if (actionMenu) return actionMenu;
    }
    return null;
}

/** Keep a branch shortcut only when its action needs an extra link.
 * Compare native action IDs, never translated labels or action paths: separate
 * actions may target the same model with different filters, views or contexts.
 * Only inspect the native permission-filtered tree, without mutating it.
 */
export function hasUniqueBranchAction(menu, entries = [menu]) {
    if (!menu.actionID || !menu.childrenTree?.length) return false;
    const actionID = String(menu.actionID);
    const containsAction = (children) => children.some((child) =>
        (child.actionID && String(child.actionID) === actionID) ||
        containsAction(child.childrenTree || [])
    );
    // A descendant action remains reachable as a leaf or its own unique branch
    // shortcut. Elsewhere, suppress only against an explicit leaf so two branch
    // shortcuts never suppress each other and make an action unreachable.
    const containsLeafAction = (menus) => menus.some((entry) =>
        entry.childrenTree?.length ? containsLeafAction(entry.childrenTree) :
            entry.actionID && String(entry.actionID) === actionID
    );
    return !containsAction(menu.childrenTree) && !containsLeafAction(entries);
}

const ARABIC_FOLD = [[/[ً-ْـ]/g, ""], [/[أإآٱ]/g, "ا"], [/ة/g, "ه"], [/ى/g, "ي"], [/ؤ/g, "و"], [/ئ/g, "ي"]];

/** Fold case, Arabic letter variants, diacritics and Arabic-Indic digits for matching. */
export function normalizeSearch(text) {
    let value = String(text || "").toLowerCase();
    for (const [pattern, replacement] of ARABIC_FOLD) value = value.replace(pattern, replacement);
    value = value.replace(/[٠-٩]/g, (digit) => String(digit.charCodeAt(0) - 0x0660))
        .replace(/[۰-۹]/g, (digit) => String(digit.charCodeAt(0) - 0x06f0));
    return value.replace(/\s+/g, " ").trim();
}

/** Every openable menu with its full path ("Purchasing / Orders / Purchase Orders"). */
export function getMenuPaths(menuService) {
    const items = [];
    const walk = (menu, parents) => {
        const path = [...parents, menu.name];
        if (menu.actionID) items.push({ menu, path: path.join(" / "), app: parents[0] || menu.name });
        for (const child of menu.childrenTree || []) walk(child, path);
    };
    for (const app of getModuleEntries(menuService)) walk(app, []);
    return items;
}

/** Menus whose path contains every word of the query, best (shortest, earliest) first. */
export function searchMenus(menuService, query, limit = 8) {
    const words = normalizeSearch(query).split(" ").filter(Boolean);
    if (!words.length) return [];
    return getMenuPaths(menuService)
        .map((item) => ({ ...item, key: normalizeSearch(item.path), leaf: normalizeSearch(item.menu.name) }))
        .filter((item) => words.every((word) => item.key.includes(word)))
        .sort((a, b) => Number(!words.every((w) => a.leaf.includes(w))) - Number(!words.every((w) => b.leaf.includes(w)))
            || a.key.length - b.key.length)
        .slice(0, limit);
}

/** The Reports hub search: catalogue sections keeping only entries whose code, name, purpose,
 * audience or place contain every word of the query; sections left empty are dropped. */
export function filterCatalogue(sections, query) {
    const words = normalizeSearch(query).split(" ").filter(Boolean);
    if (!words.length) return sections;
    return sections
        .map((section) => ({
            ...section,
            entries: section.entries.filter((entry) => {
                const text = normalizeSearch([entry.code, entry.name, entry.purpose, entry.audience, entry.where, section.label].join(" "));
                return words.every((word) => text.includes(word));
            }),
        }))
        .filter((section) => section.entries.length);
}

/* ---------------------------------------------------------------------------------------------------------------
 * Getting around (R45, 18 November 2026). The owner: "once you are in a screen, going back is difficult … the things
 * which were opened in all apps, stay open". These helpers keep the sidebar on the area of the screen shown, open
 * only that screen's group, and remember each area's last screen. They read native menus only.
 * ------------------------------------------------------------------------------------------------------------- */

export const LAST_SCREEN_KEY = "jakh.navigation.lastScreen.v1";

/**
 * The menu to show for a screen reached by link, search, breadcrumb or browser Back when the sidebar's area does
 * not contain it: among the menus opening that action, one in an app the person can open, a page before a branch.
 * `isLeaf(menu)` tells whether a menu has no visible children.
 */
export function chooseActionMenu(matches, visibleAppIds, isLeaf = () => true) {
    const visible = matches.filter((menu) => visibleAppIds.has(menu.appID));
    return visible.find((menu) => menu.id !== menu.appID && isLeaf(menu))
        || visible.find((menu) => menu.id !== menu.appID)
        || visible[0]
        || null;
}

/**
 * Accordion: opening a group closes the others. What stays open is the group just opened (with its parents) and
 * the group of the screen on show, so the person never loses where they are.
 */
export function accordionExpanded(openingPath = [], activePath = []) {
    const expanded = {};
    for (const id of [...openingPath, ...activePath.slice(0, -1)]) {
        expanded[id] = true;
    }
    return expanded;
}

/** Each area's last screen, by area XML ID → menu XML ID. Storage problems never break navigation. */
export function readLastScreens(storage) {
    try {
        const value = JSON.parse(storage?.getItem(LAST_SCREEN_KEY) || "{}");
        return value && typeof value === "object" && !Array.isArray(value) ? value : {};
    } catch {
        return {};
    }
}

export function rememberLastScreen(storage, areaXmlid, menuXmlid) {
    if (!areaXmlid || !menuXmlid || areaXmlid === menuXmlid) return;
    try {
        const screens = readLastScreens(storage);
        if (screens[areaXmlid] === menuXmlid) return;
        screens[areaXmlid] = menuXmlid;
        storage?.setItem(LAST_SCREEN_KEY, JSON.stringify(screens));
    } catch {
        // Private browsing: the area simply opens on its own page next time.
    }
}

/** The remembered screen of an area, only while it is still a page of that area the person can open. */
export function rememberedScreen(area, storage) {
    const xmlid = readLastScreens(storage)[area?.xmlid];
    if (!xmlid) return null;
    let found = null;
    const walk = (menu) => {
        for (const child of menu.childrenTree || []) {
            if (found) return;
            if (child.xmlid === xmlid && child.actionID) found = child;
            else walk(child);
        }
    };
    walk(area);
    return found;
}
