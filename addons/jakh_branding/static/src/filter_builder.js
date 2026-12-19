/** @odoo-module **/
/**
 * Custom filter (R45, 18 November 2026). The owner: "study the custom filter window fully and make sure it makes
 * sense based on best practices". The search's "Custom filter" opens this window instead of the bare rule editor:
 * - a sentence ("Show records that match all / any of these rules") with the choice explained;
 * - fields by their labels, the screen's usual fields first; related fields stay searchable in the field list;
 * - comparisons worded per field type (contains, is before, is any of, has a value …);
 * - groups of rules clearly nested, the group button labelled;
 * - a live count of the records on this screen that match, before searching;
 * - "Search and save as view", tied to Saved views; messages instead of a silently disabled button;
 * - "Include archived records" explained; English and Arabic, right to left, keyboard (Ctrl+Enter), phones.
 * The engine's rule editor, domain semantics, validation and access stay as they are; the code editor stays for
 * debug mode only.
 */

import { Component, onWillDestroy, proxy, signal, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { Domain } from "@web/core/domain";
import { DomainSelector } from "@web/core/domain_selector/domain_selector";
import { formatInteger } from "@web/views/fields/formatters";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { condition } from "@web/core/tree_editor/condition_tree";
import { domainFromTree } from "@web/core/tree_editor/domain_from_tree";
import { treeFromDomain } from "@web/core/tree_editor/tree_from_domain";
import { getOperatorEditorInfo } from "@web/core/tree_editor/tree_editor_operator_editor";
import { getDefaultValue } from "@web/core/tree_editor/tree_editor_value_editors";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { useSubEnv } from "@web/owl2/utils";
import { SearchModel } from "@web/search/search_model";
import { openSaveViewDialog } from "@jakh_branding/search_menu";
import { domainFieldNames } from "@jakh_branding/search_menu_logic";
import {
    commonFieldNames,
    defaultRuleField,
    filterOperators,
    incompleteRules,
    operatorWordKey,
    sortFieldNames,
} from "@jakh_branding/filter_builder_logic";

const OPERATOR_WORDS = {
    any_of: _t("is any of"),
    none_of: _t("is none of"),
    within: _t("is within"),
    before: _t("is before"),
    after: _t("is after"),
    less_than: _t("is less than"),
    more_than: _t("is more than"),
    on: _t("is on"),
    exactly: _t("is exactly"),
    is: _t("is"),
    is_not: _t("is not"),
    contains: _t("contains"),
    not_contains: _t("does not contain"),
    name_contains: _t("name contains"),
    name_not_contains: _t("name does not contain"),
    has_value: _t("has a value"),
    empty: _t("is empty"),
    yes: _t("is yes"),
    no: _t("is no"),
    between: _t("is between"),
    starts_with: _t("starts with"),
};

function wordFor(key, type, fallback) {
    // Option keys are the operator itself for plain comparisons; anything else keeps the engine's words.
    const word = typeof key === "string" && !key.startsWith("[") ? operatorWordKey(key, type) : null;
    return word ? OPERATOR_WORDS[word] : fallback;
}

/** The rule editor of the window: same component and semantics, plainer words and a better field order. */
export class JakhFilterDomainSelector extends DomainSelector {
    getDefaultOperator(fieldDef) {
        return filterOperators(fieldDef)?.[0] ?? super.getDefaultOperator(fieldDef);
    }

    getOperatorEditorInfo(fieldDef) {
        const operators = filterOperators(fieldDef);
        const info = operators ? getOperatorEditorInfo(operators, fieldDef) : super.getOperatorEditorInfo(fieldDef);
        const type = fieldDef?.type;
        const extractProps = info.extractProps;
        const stringify = info.stringify;
        return {
            ...info,
            extractProps: (params) => {
                const props = extractProps(params);
                return { ...props, options: props.options.map(([key, label]) => [key, wordFor(key, type, label)]) };
            },
            stringify: ([operator, negate]) =>
                (negate ? null : wordFor(operator, type, null)) || stringify([operator, negate]),
        };
    }

    getPathEditorInfo(resModel, defaultCondition) {
        const info = super.getPathEditorInfo(resModel, defaultCondition);
        const builder = this.env.jakhFilterBuilder;
        if (!builder || resModel !== builder.resModel) {
            return info;
        }
        const extractProps = info.extractProps;
        return {
            ...info,
            extractProps: (params) => ({ ...extractProps(params), sort: (fieldDefs) => sortFieldNames(fieldDefs, builder.common, user.lang) }),
        };
    }

    getDefaultCondition(fieldDefs) {
        const builder = this.env.jakhFilterBuilder;
        if (!builder) {
            return super.getDefaultCondition(fieldDefs);
        }
        const name = defaultRuleField(fieldDefs, builder.common);
        const fieldDef = fieldDefs[name];
        const operator = this.getDefaultOperator(fieldDef);
        return condition(name, operator, getDefaultValue(fieldDef, operator));
    }
}

export class JakhFilterBuilderDialog extends Component {
    static template = "jakh_branding.FilterBuilderDialog";
    static components = { Dialog, JakhFilterDomainSelector };
    props = useProps({
        close: t.function(),
        onConfirm: t.function(),
        resModel: t.string(),
        domain: t.string(),
        context: t.object().optional({}),
        defaultConnector: t.selection(["&", "|"]).optional("&"),
        isDebugMode: t.boolean().optional(false),
        editing: t.boolean().optional(false),
        common: t.array().optional([]),
        scopeDomain: t.any().optional(),
        onSaveView: t.function().optional(),
    });
    body = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.state = proxy({
            domain: this.props.domain,
            count: null,
            counting: false,
            problems: [],
            message: "",
            busy: false,
            attempted: false,
        });
        useSubEnv({ jakhFilterBuilder: { resModel: this.props.resModel, common: this.props.common } });
        this.countToken = 0;
        this.countTimer = null;
        onWillDestroy(() => clearTimeout(this.countTimer));
        this.scheduleCount();
    }

    get evalContext() {
        return { ...user.context, ...this.props.context };
    }

    get countLabel() {
        const count = this.state.count;
        if (this.state.problems.length) {
            return _t("Give each rule a value to see how many records match.");
        }
        if (count === null) {
            return this.state.counting ? _t("Counting the matching records…") : "";
        }
        if (count === 0) {
            return _t("No record on this screen matches these rules yet.");
        }
        if (count === 1) {
            return _t("1 record on this screen matches these rules.");
        }
        return _t("%s records on this screen match these rules.", formatInteger(count));
    }

    onUpdate(domain) {
        this.state.domain = domain;
        this.state.message = "";
        this.scheduleCount();
    }

    readProblems() {
        try {
            const tree = treeFromDomain(new Domain(this.state.domain));
            return incompleteRules(tree);
        } catch {
            return [];
        }
    }

    problemText(problem) {
        return _t("Rule %s needs a value.", problem.number);
    }

    scheduleCount() {
        clearTimeout(this.countTimer);
        this.state.problems = this.readProblems();
        if (this.state.problems.length) {
            this.state.count = null;
            return;
        }
        this.state.counting = true;
        this.countTimer = setTimeout(() => this.count(), 350);
    }

    async count() {
        const token = ++this.countToken;
        try {
            const rules = new Domain(this.state.domain).toList(this.evalContext);
            const domain = this.props.scopeDomain ? Domain.and([this.props.scopeDomain, rules]).toList(this.evalContext) : rules;
            const count = await this.orm.searchCount(this.props.resModel, domain, { context: this.evalContext });
            if (token === this.countToken) {
                this.state.count = count;
            }
        } catch {
            if (token === this.countToken) {
                this.state.count = null;
            }
        } finally {
            if (token === this.countToken) {
                this.state.counting = false;
            }
        }
    }

    /** True when the rules can be applied; otherwise a message says what to fix (never a silent no-op). */
    async validate() {
        if (this.state.domain === "[]") {
            this.state.message = _t("Add at least one rule, or press Cancel to keep the list as it is.");
            return false;
        }
        this.state.problems = this.readProblems();
        if (this.state.problems.length) {
            this.state.message = _t("Some rules are not finished: give each one a value, or delete it.");
            return false;
        }
        let domain;
        try {
            domain = new Domain(this.state.domain).toList(this.evalContext);
        } catch {
            this.state.message = _t("These rules can't be read. Check each rule's field and value.");
            return false;
        }
        const valid = await rpc("/web/domain/validate", { model: this.props.resModel, domain });
        if (!valid) {
            this.state.message = _t("These rules can't be used on this screen. Check each rule's field and value.");
            return false;
        }
        return true;
    }

    async apply(saveAfter = false) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.attempted = true;
        try {
            if (!(await this.validate())) return;
            await this.props.onConfirm(this.state.domain);
            this.props.close();
            if (saveAfter) {
                this.props.onSaveView?.();
            }
        } finally {
            this.state.busy = false;
        }
    }

    onKeydown(ev) {
        if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) {
            ev.preventDefault();
            ev.stopPropagation();
            this.apply();
        }
    }
}

/** The search's "Custom filter" opens the JAKH window; what it adds to the search is unchanged. */
patch(SearchModel.prototype, {
    spawnCustomFilterDialog({ domain = false, groupId = false } = {}) {
        const create = !groupId;
        const fields = this.searchViewFields;
        const searchFieldNames = Object.values(this.searchItems)
            .filter((item) => item.type === "field" && item.fieldName)
            .map((item) => item.fieldName);
        const filterFieldNames = Object.values(this.searchItems)
            .filter((item) => item.type === "filter" && item.domain && !item.invisible)
            .flatMap((item) => domainFieldNames(item.domain));
        const common = commonFieldNames(searchFieldNames, filterFieldNames).filter((name) => fields[name]);
        let startDomain = domain;
        if (!startDomain) {
            const name = defaultRuleField(fields, common);
            const fieldDef = { ...fields[name], name };
            const operator = filterOperators(fieldDef)?.[0] || "=";
            startDomain = domainFromTree(condition(name, operator, getDefaultValue(fieldDef, operator)));
        }
        const searchModel = this;
        this.dialog.add(JakhFilterBuilderDialog, {
            resModel: this.resModel,
            domain: startDomain,
            context: this.domainEvalContext,
            defaultConnector: "&",
            isDebugMode: this.debugMode.isActive(),
            editing: !create,
            common,
            scopeDomain: this.globalDomain?.length ? new Domain(this.globalDomain) : undefined,
            onConfirm: (nextDomain) => {
                if (nextDomain !== domain || create) {
                    return this.splitAndAddDomain(nextDomain, groupId);
                }
            },
            onSaveView: () => openSaveViewDialog({
                searchModel,
                config: searchModel.env.config,
                dialog: searchModel.dialog,
                notification: searchModel.notificationService,
                orm: searchModel.orm,
            }),
        });
    },
});
