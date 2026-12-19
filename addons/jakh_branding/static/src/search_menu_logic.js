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
    // A workflow stage or status; not the address field "State" (a region of a country).
    if (/(^|_)(stage|state|status)(_id)?$/.test(name) && field.relation !== "res.country.state") return 90;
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

/**
 * Group by (18 December 2026, owner: "group by doesn't make sense, hard to find what I am looking for, and is not
 * listed alphabetically"). "Any other field" offers what a person groups a list by: people, partners, projects,
 * statuses, categories and dates. Engine bookkeeping (chat presence, activity state, message counters, access
 * tokens, rank, colour, sequence), settings that are not business facts, free text, amounts and counters are not
 * offered: a group per distinct email or amount is never a useful total. Nothing here changes what a person may
 * read; it only decides what the menu lists.
 */
const GROUPABLE_KINDS = new Set(["many2one", "selection", "date", "datetime", "boolean", "many2many"]);
const TECHNICAL_NAMES = new Set([
    "im_status", "manual_im_status", "odoobot_state", "odoobot_failed", "notification_type", "signup_type",
    "color", "sequence", "karma", "rank_id", "next_rank_id", "action_id", "res_users_settings_id", "share",
    "partner_share", "active_partner", "trust", "chatter_position", "properties_base_definition_id",
    "invoice_edi_format_store", "commercial_partner_id", "calendar_last_notif_ack", "date_localization",
    "partner_latitude", "partner_longitude", "is_blacklisted", "message_bounce", "access_token", "access_url",
    "display_name", "complete_name", "email_normalized", "phone_sanitized", "write_date_tz", "user_settings_id",
    "ignore_abnormal_invoice_amount", "ignore_abnormal_invoice_date", "enforce_cities", "city_id",
    "suggest_based_on", "suggest_days", "suggest_percent", "week_day", "tz_offset", "website_id",
    "jakh_access_managed", "jakh_access_preset_version", "jakh_preset_group_ids", "jakh_extra_group_ids",
    "group_ids", "all_group_ids", "role_ids", "channel_ids", "digest_ids", "meeting_ids", "favorite_user_ids",
]);
const TECHNICAL_NAME_PATTERN = /^(message_|activity_|website_message|access_|signup_|totp_|api_key|peppol_|ubl_|odoobot|calendar_last|partner_(gid|geo|lat|long)|property_(stock_|account_(payable|receivable)_id|inbound_|outbound_)|x_studio_.*_(id|uid)$)/;
const TECHNICAL_RELATION_PATTERN = /^(ir\.|res\.groups$|res\.users\.settings|mail\.|bus\.|base\.|digest\.|discuss\.|gamification\.|properties\.|auth_|iap\.|sms\.|spreadsheet\.|website$|calendar\.(event|alarm|filters)$)/;
const KEPT_BOOLEANS = new Set(["active", "is_company", "locked", "acknowledged"]);

/** True for a field a business user never groups by (see above). `field` is the engine's field definition. */
export function isTechnicalGroupField(name, field = {}) {
    const label = String(field.string || "");
    if (!GROUPABLE_KINDS.has(field.type)) return true;
    if (TECHNICAL_NAMES.has(name) || TECHNICAL_NAME_PATTERN.test(name)) return true;
    if (field.relation && TECHNICAL_RELATION_PATTERN.test(field.relation)) return true;
    // An "… ID" label or a label that still shows the field's code name is engine wiring, not a heading.
    if (/\bID$/.test(label) || label.includes("_") || /sha-?256|token|hash/i.test(label)) return true;
    if (field.type === "boolean" && !KEPT_BOOLEANS.has(name) && !/^(is|has)_/.test(name)) return true;
    // Many-to-many groups count a record once per tag: only tags and categories read as a sensible total.
    if (field.type === "many2many" && !/(^|_)(tag|categ|category)(_ids?)?$/.test(name)) return true;
    return false;
}

/** A label as two labels are compared for repeats: case, spaces and Arabic letter forms ignored. */
function labelKey(label) {
    return normalizeText(label).replace(/\s+/g, " ");
}

/** Alphabetical order in the person's language (Arabic letters in Arabic order; "Item 2" before "Item 10"). */
export function labelCollator(lang) {
    const locale = String(lang || "en").replace("_", "-").split("@")[0];
    try {
        return new Intl.Collator([locale, "en"], { sensitivity: "base", numeric: true });
    } catch {
        return new Intl.Collator("en", { sensitivity: "base", numeric: true });
    }
}

export function sortByLabel(fields, lang) {
    const collator = labelCollator(lang);
    return [...fields].sort((a, b) => collator.compare(String(a.string || a.name), String(b.string || b.name))
        || String(a.name).localeCompare(String(b.name)));
}

/**
 * The "Any other field" list: business fields the view does not already offer (by field or by label, so
 * "Company" is never listed twice), each label once, A to Z in the person's language. `offeredLabels` are the
 * Suggested entries' labels. With `limit`, the most useful `limit` fields, still listed A to Z.
 */
export function rankGroupableFields(fields, offeredNames = new Set(), { offeredLabels = [], lang = "en", limit = 0 } = {}) {
    const seen = new Set([...offeredLabels].map(labelKey));
    const usable = [];
    const collator = labelCollator(lang);
    const candidates = fields
        .filter((field) => !offeredNames.has(field.name) && field.type !== "properties" && !field.isProperty
            && !isTechnicalGroupField(field.name, field))
        // When two fields share a label, keep the more useful one ("Company" over "Company" on the partner).
        .map((field) => ({ field, score: groupByScore(field.name, field) }))
        .sort((a, b) => b.score - a.score || collator.compare(String(a.field.string), String(b.field.string)));
    for (const { field, score } of candidates) {
        const key = labelKey(field.string || field.name);
        if (!key || seen.has(key)) continue;
        seen.add(key);
        usable.push({ field, score });
    }
    const chosen = limit ? usable.slice(0, limit) : usable;
    return sortByLabel(chosen.map(({ field }) => field), lang);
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
