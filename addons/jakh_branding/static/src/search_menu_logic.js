/** @odoo-module **/
/**
 * Search panel (R45, 18 November 2026): the pure rules behind the redesigned Filters / Group by / Saved views
 * panel. No imports, so the frontend test loads this file as it is. Nothing here changes a filter's domain,
 * context or access: it only decides headings, order and what a typed word matches.
 */

/** The headings filters are shown under, in the order a heading first appears in the view's own filters. */
export const FILTER_HEADINGS = ["type", "status", "ownership", "dates", "activities", "other"];

const OWNERSHIP_FIELDS = new Set(["user_id", "user_ids", "create_uid", "write_uid", "employee_id", "employee_ids",
    "manager_id", "responsible_id", "requested_by", "requester_id", "reviewer_id", "approver_id", "member_ids",
    "message_is_follower", "message_partner_ids", "favorite_user_ids", "is_favorite", "assigned_to", "owner_id"]);
const STATUS_FIELDS = new Set(["state", "stage_id", "active", "status", "kanban_state", "priority", "payment_state",
    "invoice_status", "probability", "is_blocked", "is_closed", "fold", "approval_state", "is_won", "is_lost",
    "won_status", "delivery_status", "receipt_status", "is_late", "has_late_products", "quality_state"]);
const TYPE_FIELDS = new Set(["type", "move_type", "company_type", "is_company", "categ_id", "category_id", "tag_ids",
    "product_type", "detailed_type", "picking_type_code", "picking_type_id", "customer_rank", "supplier_rank",
    "journal_id", "team_id", "employee_type", "contract_type_id", "sale_ok", "purchase_ok", "is_storable"]);

/** Field names a domain string compares, e.g. `[('state', '=', 'draft'), ('user_id', '=', uid)]` → state, user_id. */
export function domainFieldNames(domain) {
    const names = [];
    const text = typeof domain === "string" ? domain : JSON.stringify(domain || []);
    const leaf = /[[(]\s*['"]([A-Za-z_][\w.]*)['"]\s*,\s*['"]([=!<>]{1,2}|=?i?like|not i?like|not in|in|child_of|parent_of|any|not any|=\?)['"]/g;
    for (const match of text.matchAll(leaf)) {
        names.push(match[1]);
    }
    return names;
}

/** The heading of one field compared by a filter, or null when the field alone says nothing. */
export function fieldHeading(name, field = {}) {
    const base = name.split(".")[0];
    if (base.startsWith("activity_") || ["message_needaction", "message_has_error", "my_activity_date_deadline",
        "message_has_sms_error"].includes(base)) {
        return "activities";
    }
    if (OWNERSHIP_FIELDS.has(base) || field.relation === "res.users" || field.relation === "hr.employee") {
        return "ownership";
    }
    if (STATUS_FIELDS.has(base) || /(^|_)(state|status|stage)(_id)?$/.test(base)) {
        return "status";
    }
    if (TYPE_FIELDS.has(base) || /_type(_id|_code)?$/.test(base) || /^categ|categor|(^|_)tag_ids$/.test(base)
        || /_rank$/.test(base)) {
        return "type";
    }
    if (["date", "datetime"].includes(field.type)) {
        return "dates";
    }
    if (field.type === "selection") {
        return "type";
    }
    return null;
}

/** Status beats dates ("Overdue" compares a date and a payment status); activities and ownership beat both. */
const PRIORITY = ["activities", "ownership", "status", "type", "dates"];

/** The heading one native filter belongs under. `fields` are the search view's fields (name → definition). */
export function classifyFilter(item, fields = {}) {
    if (["dateFilter", "relativeFilter"].includes(item.type)) {
        return "dates";
    }
    const context = String(item.context || "");
    if (/\buid\b|user\.id|user\.employee/.test(String(item.domain || "")) && !/date/.test(String(item.domain || ""))) {
        return "ownership";
    }
    const headings = new Set(domainFieldNames(item.domain).map((name) => fieldHeading(name, fields[name.split(".")[0]])));
    for (const heading of PRIORITY) {
        if (headings.has(heading)) {
            return heading;
        }
    }
    if (/group_by/.test(context)) {
        return "other";
    }
    return "other";
}

/**
 * Native filter groups (items sharing a groupNumber are OR'ed together; separate groups are AND'ed) put under
 * headings. A group keeps its items and its order; a heading takes the place where its first group stood.
 * Returns [{ key, groups: [[item, ...], ...] }].
 */
export function groupFilterItems(items, fields = {}) {
    const groups = [];
    let current = null;
    for (const item of items) {
        if (!current || current.number !== item.groupNumber) {
            current = { number: item.groupNumber, items: [] };
            groups.push(current);
        }
        current.items.push(item);
    }
    const sections = [];
    const byKey = new Map();
    for (const group of groups) {
        const votes = new Map();
        for (const item of group.items) {
            const key = classifyFilter(item, fields);
            votes.set(key, (votes.get(key) || 0) + 1);
        }
        // The heading most of the group's filters point to; ties go to the stronger heading.
        let key = "other";
        let best = 0;
        for (const candidate of [...PRIORITY, "other"]) {
            if ((votes.get(candidate) || 0) > best) {
                best = votes.get(candidate);
                key = candidate;
            }
        }
        if (!byKey.has(key)) {
            const section = { key, groups: [] };
            byKey.set(key, section);
            sections.push(section);
        }
        byKey.get(key).groups.push(group.items);
    }
    // Filters without a clear heading come last, whatever their place in the view.
    return [...sections.filter((s) => s.key !== "other"), ...sections.filter((s) => s.key === "other")];
}

/** How useful a field is to group by: stages and people first, then partners/projects, then dates. */
export function groupByScore(name, field = {}) {
    const type = field.type;
    if (/(^|_)(stage|state|status)(_id)?$/.test(name)) return 90;
    if (field.relation === "res.users" || field.relation === "hr.employee" || /(^|_)user_id$/.test(name)) return 80;
    if (["partner_id", "project_id", "company_id", "customer_id", "vendor_id", "department_id", "analytic_account_id",
        "team_id", "warehouse_id", "location_id", "product_id", "categ_id", "job_id"].includes(name)) return 70;
    if (type === "many2one") return 60;
    if (type === "selection") return 50;
    if (type === "date" || type === "datetime") return name === "create_date" || name === "write_date" ? 25 : 40;
    if (type === "boolean") return 30;
    if (type === "many2many" || type === "tags") return 20;
    return 10;
}

/** Groupable fields not already offered by the view, most useful first, then by their label. */
export function rankGroupableFields(fields, offeredNames = new Set()) {
    return fields
        .filter((field) => !offeredNames.has(field.name) && field.type !== "properties" && !field.isProperty)
        .map((field) => ({ field, score: groupByScore(field.name, field) }))
        .sort((a, b) => b.score - a.score || String(a.field.string).localeCompare(String(b.field.string)))
        .map(({ field }) => field);
}

/**
 * Text as the panel compares it: lower case, Latin accents removed, Arabic short vowels and tatweel removed,
 * the alef, ya and ta marbuta forms made one, so "أمر شراء" also matches "امر شراء".
 */
export function normalizeText(text) {
    return String(text || "")
        .normalize("NFKD")
        .replace(/[̀-ͯ]/g, "")
        .replace(/[ً-ٰٟـ]/g, "")
        .replace(/[آأإٱ]/g, "ا")
        .replace(/ى/g, "ي")
        .replace(/ة/g, "ه")
        .toLowerCase()
        .trim();
}

/** Every typed word must appear in the text (words in any order). An empty query matches everything. */
export function matchesQuery(text, query) {
    const words = normalizeText(query).split(/\s+/).filter(Boolean);
    if (!words.length) return true;
    const haystack = normalizeText(text);
    return words.every((word) => haystack.includes(word));
}

/**
 * The quick date periods. Bounds are the engine's own relative dates, worked out by the server on the day the
 * search runs, in the user's time zone (Asia/Dubai for UAE users): a saved view stays current. Months and years
 * are calendar ones (January to December). "Last 12 months" is the same window as the R44 dashboards: from the
 * same day a year ago (the day after) up to today, shifted by whole years.
 */
export const QUICK_DATES = ["this_month", "jakh_last_12_months", "this_year"];

export function quickDateBounds(period, offset = 0) {
    if (period === "this_month") {
        const shift = (n) => (n ? ` ${n > 0 ? "+" : "-"}${Math.abs(n)}m` : "");
        return [`today =1d${shift(offset)}`, `today =1d${shift(offset + 1)}`];
    }
    if (period === "this_year") {
        const shift = (n) => (n ? ` ${n > 0 ? "+" : "-"}${Math.abs(n)}y` : "");
        return [`today =1d =1m${shift(offset)}`, `today =1d =1m${shift(offset + 1)}`];
    }
    if (period === "jakh_last_12_months") {
        const lower = 12 * offset - 12;
        const upper = 12 * offset;
        const months = (n) => (n ? ` ${n > 0 ? "+" : "-"}${Math.abs(n)}m` : "");
        return [`today${months(lower)} +1d`, `today${months(upper)} +1d`];
    }
    throw new Error(`Unknown quick date period ${period}`);
}

/** A domain (Python literal text) for a quick date on a field the view has no date filter for. */
export function quickDateDomain(fieldName, period) {
    const [lower, upper] = quickDateBounds(period, 0);
    return `[(${JSON.stringify(fieldName)}, ">=", ${JSON.stringify(lower)}), (${JSON.stringify(fieldName)}, "<", ${JSON.stringify(upper)})]`;
}

/** Date fields to offer quick dates on when the view has no date filter: business dates before "Created on". */
const FALLBACK_DATE_FIELDS = ["date", "date_order", "invoice_date", "date_start", "date_from", "date_planned",
    "scheduled_date", "date_deadline", "request_date", "date_approve", "create_date"];

export function fallbackDateFields(fields = {}) {
    return FALLBACK_DATE_FIELDS.filter((name) => {
        const field = fields[name];
        return field && ["date", "datetime"].includes(field.type) && field.searchable !== false && field.store !== false;
    });
}

/** Saved views split as the panel lists them: mine (just me, or shared by me) and shared with me by others. */
export function splitSavedViews(favorites, mineIds = new Set()) {
    const mine = [];
    const shared = [];
    for (const favorite of favorites) {
        const isPrivate = (favorite.userIds || []).length === 1;
        if (isPrivate || mineIds.has(favorite.serverSideId)) {
            mine.push(favorite);
        } else {
            shared.push(favorite);
        }
    }
    return { mine, shared };
}

/** Who a saved view is shared with: "me", "everyone" (no users listed) or "team" (several people). */
export function sharingOf(favorite) {
    const users = favorite.userIds || [];
    if (users.length === 1) return "me";
    return users.length ? "team" : "everyone";
}

/** The users a "My team" share covers: me first, then the colleagues found, each once. */
export function teamUserIds(myUserId, colleagueUserIds = []) {
    return [myUserId, ...colleagueUserIds.filter((id) => id && id !== myUserId)]
        .filter((id, index, all) => all.indexOf(id) === index);
}
