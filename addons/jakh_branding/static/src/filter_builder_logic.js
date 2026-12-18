/** @odoo-module **/
/**
 * Custom filter (R45, 18 November 2026): the pure rules behind the "Build a filter" window. No imports, so the
 * frontend test loads this file as it is. The engine's domain semantics are unchanged: these rules only choose
 * which comparisons are offered for a field type, how they read, which fields come first, and which rules are
 * still incomplete.
 */

/** Comparisons offered per field type, most common first. Every one is a native domain operator. */
export function filterOperators(fieldDef = {}) {
    if (fieldDef.is_property) {
        return null; // the engine's own list
    }
    switch (fieldDef.type) {
        case "boolean":
            return ["set", "not set"];
        case "selection":
            return ["in", "not in", "set", "not set"];
        case "char":
        case "text":
        case "html":
            return ["ilike", "not ilike", "=", "!=", "starts with", "set", "not set"];
        case "date":
        case "datetime":
            return ["in range", "<", ">", "=", "set", "not set"];
        case "integer":
        case "float":
        case "monetary":
            return ["=", "!=", ">", "<", "between"];
        case "many2one":
        case "many2many":
        case "one2many":
            return ["in", "not in", "ilike", "not ilike", "set", "not set"];
        default:
            return null;
    }
}

/**
 * The plain-language key of a comparison for a field type (the component turns the key into translated words).
 * Returns null to keep the engine's own words.
 */
export function operatorWordKey(operator, type) {
    const isDate = type === "date" || type === "datetime";
    const isNumber = ["integer", "float", "monetary"].includes(type);
    const isRelation = ["many2one", "many2many", "one2many"].includes(type);
    switch (operator) {
        case "in":
            return "any_of";
        case "not in":
            return "none_of";
        case "in range":
            return "within";
        case "<":
            return isDate ? "before" : isNumber ? "less_than" : null;
        case ">":
            return isDate ? "after" : isNumber ? "more_than" : null;
        case "=":
            return isDate ? "on" : type === "char" || type === "text" || type === "html" ? "exactly" : "is";
        case "!=":
            return "is_not";
        case "ilike":
            return isRelation ? "name_contains" : "contains";
        case "not ilike":
            return isRelation ? "name_not_contains" : "not_contains";
        case "set":
            return type === "boolean" ? "yes" : "has_value";
        case "not set":
            return type === "boolean" ? "no" : "empty";
        case "between":
            return "between";
        case "starts with":
            return "starts_with";
        default:
            return null;
    }
}

/**
 * Fields a person filters on most come first: the fields the screen's search already offers, the fields its own
 * filters use, then the record's name, people, partners, status and main dates; everything else follows by label.
 */
const COMMON_NAMES = ["name", "display_name", "partner_id", "user_id", "state", "stage_id", "date", "date_order",
    "invoice_date", "project_id", "company_id", "amount_total", "create_date"];

export function commonFieldNames(searchFieldNames = [], filterFieldNames = []) {
    const names = [];
    for (const name of [...searchFieldNames, ...filterFieldNames, ...COMMON_NAMES]) {
        const base = String(name).split(".")[0];
        if (base && !names.includes(base)) {
            names.push(base);
        }
    }
    return names;
}

/**
 * Sort a model's fields: the common ones in their order, then the rest alphabetically by label in the person's
 * language (Arabic letters in Arabic order, upper and lower case together, "Item 2" before "Item 10").
 */
export function sortFieldNames(fieldDefs, common = [], lang = "en") {
    const known = common.filter((name) => fieldDefs[name]);
    let collator;
    try {
        collator = new Intl.Collator([String(lang || "en").replace("_", "-").split("@")[0], "en"], { sensitivity: "base", numeric: true });
    } catch {
        collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });
    }
    const rest = Object.keys(fieldDefs)
        .filter((name) => !known.includes(name))
        .sort((a, b) => collator.compare(String(fieldDefs[a].string || a), String(fieldDefs[b].string || b)) || a.localeCompare(b));
    return [...known, ...rest];
}

/** The first common field that can be filtered on, for a new rule. */
export function defaultRuleField(fieldDefs, common = []) {
    const usable = (name) => fieldDefs[name] && fieldDefs[name].searchable !== false
        && !["json", "properties", "binary", "separator"].includes(fieldDefs[name].type);
    return common.find(usable) || Object.keys(fieldDefs).find(usable) || "id";
}

/**
 * Rules still missing a value, numbered as the person sees them (1, 2, … from the top, nested groups included).
 * `tree` is the engine's condition tree. Returns [{ number, path }].
 */
export function incompleteRules(tree) {
    const problems = [];
    let number = 0;
    const visit = (node) => {
        if (!node) return;
        if (node.type === "connector") {
            node.children.forEach(visit);
            return;
        }
        if (node.type !== "condition") {
            number += 1;
            return;
        }
        number += 1;
        const { operator, value } = node;
        const empty = (v) => v === "" || v === null || v === undefined || (Array.isArray(v) && v.length === 0);
        let missing = false;
        if (["in", "not in"].includes(operator)) {
            missing = empty(value);
        } else if (["ilike", "not ilike", "starts with", "like", "not like"].includes(operator)) {
            missing = empty(value);
        } else if (operator === "between") {
            missing = !Array.isArray(value) || value.some(empty);
        } else if (["<", ">", "<=", ">="].includes(operator)) {
            missing = empty(value) || value === false;
        }
        if (missing) {
            problems.push({ number, path: node.path });
        }
        if (node.value && typeof node.value === "object" && node.value.type) {
            visit(node.value);
        }
    };
    visit(tree);
    return problems;
}
