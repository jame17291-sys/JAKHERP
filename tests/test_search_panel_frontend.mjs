/** R45 search panel, custom filter window and getting around (18 November 2026). The pure rules run as they are;
 * the engine patches run against small stand-ins for the native search model, menu and dialog. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const branding = new URL('../addons/jakh_branding/', import.meta.url);
const core = new URL('../addons/jakh_core/', import.meta.url);
const read = (base, path) => fs.readFileSync(new URL(path, base), 'utf8');
const asModule = (text) => import(`data:text/javascript;base64,${Buffer.from(text).toString('base64')}`);

const logic = await asModule(read(branding, 'static/src/search_menu_logic.js'));
const filterLogic = await asModule(read(branding, 'static/src/filter_builder_logic.js'));
const navigation = await asModule(read(core, 'static/src/navigation.js'));
const snapshot = (value) => JSON.parse(JSON.stringify(value));
let assertions = 0;
const check = (fn) => { fn(); assertions += 1; };
const same = (actual, expected, message) => assert.deepEqual(snapshot(actual), snapshot(expected), message);

// ---------------------------------------------------------------------------------------------------------------
// Filters under headings, the view's own groups intact (same group = OR, different groups = AND).
// ---------------------------------------------------------------------------------------------------------------
const fields = {
    state: { type: 'selection' }, move_type: { type: 'selection' }, invoice_user_id: { type: 'many2one', relation: 'res.users' },
    invoice_date_due: { type: 'date' }, payment_state: { type: 'selection' }, active: { type: 'boolean' },
    activity_date_deadline: { type: 'date' }, is_move_sent: { type: 'boolean' },
};
check(() => assert.deepEqual(logic.domainFieldNames("[('state', '=', 'draft'), ('invoice_user_id', '=', uid)]"), ['state', 'invoice_user_id']));
check(() => assert.deepEqual(logic.domainFieldNames('[["partner_id.country_id", "in", [1]]]'), ['partner_id.country_id']));
const invoiceFilters = [
    { id: 1, groupNumber: 1, description: 'My Invoices', domain: "[('invoice_user_id', '=', uid)]" },
    { id: 2, groupNumber: 2, description: 'Draft', domain: "[('state', '=', 'draft')]" },
    { id: 3, groupNumber: 2, description: 'Posted', domain: "[('state', '=', 'posted')]" },
    { id: 4, groupNumber: 3, description: 'Invoices', domain: "[('move_type', '=', 'out_invoice')]" },
    { id: 5, groupNumber: 4, description: 'Overdue', domain: "[('invoice_date_due', '<', time.strftime('%Y-%m-%d')), ('payment_state', 'in', ('not_paid', 'partial'))]" },
    { id: 6, groupNumber: 5, description: 'Not Sent', domain: "[('is_move_sent', '=', False)]" },
    { id: 7, groupNumber: 6, type: 'dateFilter', description: 'Invoice Date' },
    { id: 8, groupNumber: 7, description: 'Archived', domain: "[('active', '=', False)]" },
    { id: 9, groupNumber: 8, description: 'Late Activities', domain: "[('activity_date_deadline', '<', context_today())]" },
];
const sections = logic.groupFilterItems(invoiceFilters, fields);
check(() => assert.deepEqual(sections.map((s) => s.key), ['ownership', 'status', 'type', 'dates', 'activities', 'other']));
check(() => assert.deepEqual(sections[1].groups.map((g) => g.map((i) => i.id)), [[2, 3], [5], [8]], 'native groups kept, "Overdue" is a status, archived too'));
check(() => assert.deepEqual(sections.at(-1).groups.flat().map((i) => i.id), [6], 'filters without a clear heading come last'));
check(() => assert.equal(sections.flatMap((s) => s.groups.flat()).length, invoiceFilters.length, 'every native filter is listed once'));

// Group by: stages and people first, then partners, dates; fields the view already offers are not repeated.
const groupable = [
    { name: 'create_date', string: 'Created on', type: 'datetime' }, { name: 'partner_id', string: 'Customer', type: 'many2one' },
    { name: 'stage_id', string: 'Stage', type: 'many2one' }, { name: 'user_id', string: 'Salesperson', type: 'many2one', relation: 'res.users' },
    { name: 'tag_ids', string: 'Tags', type: 'many2many' }, { name: 'priority', string: 'Priority', type: 'selection' },
    { name: 'date_deadline', string: 'Expected closing', type: 'date' }, { name: 'x_props', string: 'Props', type: 'properties' },
];
check(() => assert.deepEqual(logic.rankGroupableFields(groupable, new Set(['user_id'])).map((f) => f.name),
    ['create_date', 'partner_id', 'date_deadline', 'priority', 'stage_id', 'tag_ids'], 'A to Z by label'));

// Group by (18 December 2026, owner's Users screenshot): A to Z, no repeat of a suggested label, no engine fields.
const users = [
    { name: 'activity_state', string: 'Activity State', type: 'selection' },
    { name: 'manual_im_status', string: 'IM status manually set by the user', type: 'selection' },
    { name: 'odoobot_state', string: 'JAKH Assistant Status', type: 'selection' },
    { name: 'state_id', string: 'State', type: 'many2one', relation: 'res.country.state' },
    { name: 'create_uid', string: 'Created by', type: 'many2one', relation: 'res.users' },
    { name: 'company_id', string: 'Company', type: 'many2one', relation: 'res.company' },
    { name: 'parent_id', string: 'Related Company', type: 'many2one', relation: 'res.partner' },
    { name: 'city_id', string: 'City ID', type: 'many2one', relation: 'res.city' },
    { name: 'action_id', string: 'Home Action', type: 'many2one', relation: 'ir.actions.actions' },
    { name: 'next_rank_id', string: 'Next Rank', type: 'many2one', relation: 'gamification.karma.rank' },
    { name: 'property_account_payable_id', string: 'Account Payable', type: 'many2one', relation: 'account.account' },
    { name: 'jakh_access_preset_id', string: 'Applied access preset', type: 'many2one', relation: 'jakh.access.preset' },
    { name: 'country_id', string: 'Country', type: 'many2one', relation: 'res.country' },
    { name: 'group_ids', string: 'Groups', type: 'many2many', relation: 'res.groups' },
    { name: 'category_id', string: 'Tags', type: 'many2many', relation: 'res.partner.category' },
    { name: 'share', string: 'Share User', type: 'boolean' },
    { name: 'is_company', string: 'Is a Company', type: 'boolean' },
    { name: 'email', string: 'Email', type: 'char' },
    { name: 'karma', string: 'Karma', type: 'integer' },
    { name: 'jakh_demo_email_sha', string: 'Demo sign-in email (SHA-256)', type: 'selection' },
    { name: 'create_date', string: 'Created on', type: 'datetime' },
    { name: 'message_main_attachment_id', string: 'Main Attachment', type: 'many2one', relation: 'ir.attachment' },
];
const otherUsers = logic.rankGroupableFields(users, new Set(['lang']), { offeredLabels: ['Company', 'Language'] });
check(() => assert.deepEqual(otherUsers.map((f) => f.string),
    ['Applied access preset', 'Country', 'Created by', 'Created on', 'Is a Company', 'Related Company', 'State', 'Tags']));
check(() => assert.ok(!otherUsers.some((f) => f.string === 'Company'), 'a suggested label is not listed again'));
const shortList = logic.rankGroupableFields(users, new Set(), { limit: 3 });
check(() => assert.deepEqual(shortList.map((f) => f.string), ['Applied access preset', 'Company', 'Created by']),
    'closed list: the most useful few, still A to Z');
check(() => assert.deepEqual(logic.rankGroupableFields([
    { name: 'a', string: 'company', type: 'many2one' }, { name: 'company_id', string: 'Company', type: 'many2one' },
]).map((f) => f.name), ['company_id'], 'one entry per label, the more useful field kept'));
// Arabic labels sort in Arabic letter order; numbers sort as numbers.
const arabic = [{ name: 'c', string: 'المورد', type: 'many2one' }, { name: 'a', string: 'الحالة', type: 'selection' },
    { name: 'b', string: 'تاريخ الطلب', type: 'date' }, { name: 'd', string: 'المشتري', type: 'many2one' }];
check(() => assert.deepEqual(logic.sortByLabel(arabic, 'ar_001').map((f) => f.string), ['الحالة', 'المشتري', 'المورد', 'تاريخ الطلب'], 'Arabic letter order (alef before ta)'));
check(() => assert.deepEqual(logic.sortByLabel([{ name: 'x', string: 'Level 10' }, { name: 'y', string: 'level 2' }], 'en_US')
    .map((f) => f.string), ['level 2', 'Level 10']));
check(() => assert.ok(logic.isTechnicalGroupField('activity_state', { type: 'selection', string: 'Activity State' })));
check(() => assert.ok(!logic.isTechnicalGroupField('state', { type: 'selection', string: 'Status' })));
check(() => assert.ok(logic.isTechnicalGroupField('partner_ref', { type: 'char', string: 'Vendor Reference' }), 'free text is not a group'));

// The "Find" box: Arabic letter forms and diacritics fold; every word must match.
check(() => assert.equal(logic.normalizeText('أمرُ الشراءِ'), 'امر الشراء'));
check(() => assert.ok(logic.matchesQuery('أوامر الشراء المتأخرة', 'اوامر متاخره')));
check(() => assert.ok(logic.matchesQuery('Sales Team', 'team sal')));
check(() => assert.ok(!logic.matchesQuery('Sales Team', 'teams')));
check(() => assert.ok(logic.matchesQuery('anything', '  ')));

// Quick dates: engine relative dates, worked out by the server in the user's time zone on the day the search runs.
check(() => assert.deepEqual(logic.quickDateBounds('this_month'), ['today =1d', 'today =1d +1m']));
check(() => assert.deepEqual(logic.quickDateBounds('this_month', -1), ['today =1d -1m', 'today =1d']));
check(() => assert.deepEqual(logic.quickDateBounds('this_year'), ['today =1d =1m', 'today =1d =1m +1y']));
check(() => assert.deepEqual(logic.quickDateBounds('jakh_last_12_months'), ['today -12m +1d', 'today +1d']),
    'the R44 dashboards\' twelve months: from the day after the same date a year ago up to today');
check(() => assert.deepEqual(logic.quickDateBounds('jakh_last_12_months', -1), ['today -24m +1d', 'today -12m +1d']));
check(() => assert.equal(logic.quickDateDomain('create_date', 'this_year'),
    '[("create_date", ">=", "today =1d =1m"), ("create_date", "<", "today =1d =1m +1y")]'));
check(() => assert.deepEqual(logic.fallbackDateFields({ name: { type: 'char' }, create_date: { type: 'datetime' }, date_order: { type: 'datetime' } }),
    ['date_order', 'create_date'], 'a business date before "Created on"'));

// Saved views: mine (just me, or shared by me) and shared with me by others.
const favorites = [{ serverSideId: 1, userIds: [7] }, { serverSideId: 2, userIds: [] }, { serverSideId: 3, userIds: [7, 8, 9] }, { serverSideId: 4, userIds: [8, 7] }];
const saved = logic.splitSavedViews(favorites, new Set([3]));
check(() => assert.deepEqual(saved.mine.map((f) => f.serverSideId), [1, 3]));
check(() => assert.deepEqual(saved.shared.map((f) => f.serverSideId), [2, 4]));
check(() => assert.deepEqual(favorites.map(logic.sharingOf), ['me', 'everyone', 'team', 'team']));
check(() => assert.deepEqual(logic.teamUserIds(7, [8, 7, 9, 8, false]), [7, 8, 9], 'me first, each colleague once'));

// ---------------------------------------------------------------------------------------------------------------
// Custom filter window rules.
// ---------------------------------------------------------------------------------------------------------------
check(() => assert.deepEqual(filterLogic.filterOperators({ type: 'many2one' }), ['in', 'not in', 'ilike', 'not ilike', 'set', 'not set']));
check(() => assert.deepEqual(filterLogic.filterOperators({ type: 'date' }), ['in range', '<', '>', '=', 'set', 'not set']));
check(() => assert.equal(filterLogic.filterOperators({ type: 'many2one', is_property: true }), null, 'properties keep the engine list'));
const words = (type, ops) => ops.map((op) => filterLogic.operatorWordKey(op, type));
check(() => assert.deepEqual(words('date', ['in range', '<', '>', '=', 'set', 'not set']), ['within', 'before', 'after', 'on', 'has_value', 'empty']));
check(() => assert.deepEqual(words('many2one', ['in', 'not in', 'ilike']), ['any_of', 'none_of', 'name_contains']));
check(() => assert.deepEqual(words('char', ['ilike', '=', 'starts with']), ['contains', 'exactly', 'starts_with']));
check(() => assert.deepEqual(words('boolean', ['set', 'not set']), ['yes', 'no']));
check(() => assert.deepEqual(words('monetary', ['>', '<', 'between']), ['more_than', 'less_than', 'between']));
const common = filterLogic.commonFieldNames(['name', 'partner_id'], ['state', 'partner_id.country_id']);
check(() => assert.deepEqual(common.slice(0, 3), ['name', 'partner_id', 'state']));
const defs = { zeta: { string: 'Zeta' }, name: { string: 'Number' }, alpha: { string: 'Alpha' }, partner_id: { string: 'Customer' } };
check(() => assert.deepEqual(filterLogic.sortFieldNames(defs, common), ['name', 'partner_id', 'alpha', 'zeta']));
check(() => assert.deepEqual(filterLogic.sortFieldNames({ b: { string: 'beta' }, a: { string: 'Alpha' }, z: { string: 'Zeta' } }, [], 'ar_001'),
    ['a', 'b', 'z'], 'upper and lower case sort together'));
check(() => assert.equal(filterLogic.defaultRuleField({ id: { type: 'integer' }, x: { type: 'json' }, partner_id: { type: 'many2one' } }, ['x', 'partner_id']), 'partner_id'));
const tree = { type: 'connector', value: '&', children: [
    { type: 'condition', path: 'partner_id', operator: 'in', value: [] },
    { type: 'condition', path: 'name', operator: 'ilike', value: 'Tower' },
    { type: 'connector', value: '|', children: [
        { type: 'condition', path: 'amount_total', operator: 'between', value: [100, ''] },
        { type: 'condition', path: 'date', operator: '<', value: '2026-11-01' },
    ] },
] };
check(() => assert.deepEqual(filterLogic.incompleteRules(tree), [{ number: 1, path: 'partner_id' }, { number: 3, path: 'amount_total' }]));

// ---------------------------------------------------------------------------------------------------------------
// Getting around.
// ---------------------------------------------------------------------------------------------------------------
const menus = [
    { id: 10, appID: 10, actionID: 50, xmlid: 'jakh_core.menu_area_finance' },
    { id: 11, appID: 10, actionID: 51, xmlid: 'account.menu_action_move_out_invoice_type' },
    { id: 12, appID: 12, actionID: 51, xmlid: 'hidden.app.copy' },
    { id: 13, appID: 10, actionID: 51, xmlid: 'account.branch' },
];
check(() => assert.equal(navigation.chooseActionMenu(menus.filter((m) => m.actionID === 51), new Set([10]), (m) => m.id !== 13).id, 11,
    'a page of an app the person can open, never a hidden app, a page before a branch'));
check(() => assert.equal(navigation.chooseActionMenu([menus[0]], new Set([10])).id, 10, 'an area page itself'));
check(() => assert.deepEqual(navigation.accordionExpanded([3, 4], [1, 2, 9]), { 3: true, 4: true, 1: true, 2: true },
    'the group opened and the current screen\'s group stay open; the screen itself is not a group'));
const storage = { data: {}, getItem(key) { return this.data[key] ?? null; }, setItem(key, value) { this.data[key] = value; } };
navigation.rememberLastScreen(storage, 'jakh_core.menu_area_finance', 'account.menu_action_move_out_invoice_type');
navigation.rememberLastScreen(storage, 'jakh_core.menu_area_finance', 'jakh_core.menu_area_finance');
check(() => assert.deepEqual(navigation.readLastScreens(storage), { 'jakh_core.menu_area_finance': 'account.menu_action_move_out_invoice_type' }));
const area = { xmlid: 'jakh_core.menu_area_finance', childrenTree: [{ xmlid: 'x', childrenTree: [{ xmlid: 'account.menu_action_move_out_invoice_type', actionID: 51, name: 'Invoices' }] }] };
check(() => assert.equal(navigation.rememberedScreen(area, storage).name, 'Invoices'));
check(() => assert.equal(navigation.rememberedScreen({ xmlid: 'jakh_core.menu_area_finance', childrenTree: [] }, storage), null,
    'a screen no longer open to the person is forgotten'));
check(() => assert.deepEqual(navigation.readLastScreens({ getItem() { throw new Error('private'); } }), {}));
check(() => assert.deepEqual(navigation.readLastScreens({ getItem: () => '[1]' }), {}));

// ---------------------------------------------------------------------------------------------------------------
// The engine patches, run against stand-ins.
// ---------------------------------------------------------------------------------------------------------------
/** The engine's patch(): the extension's `super` reaches the previous definition. */
function patch(target, extension) {
    const previous = Object.create(Object.getPrototypeOf(target));
    for (const key of Reflect.ownKeys(extension)) {
        const descriptor = Object.getOwnPropertyDescriptor(target, key);
        if (descriptor) Object.defineProperty(previous, key, descriptor);
    }
    Object.setPrototypeOf(extension, previous);
    for (const key of Reflect.ownKeys(extension)) {
        Object.defineProperty(target, key, Object.getOwnPropertyDescriptor(extension, key));
    }
}
const chain = () => new Proxy(function () {}, { get: () => chain(), apply: () => chain() });
const sprintf = (text, ...args) => args.reduce((value, arg) => value.replace('%s', arg), String(text));
const stripModule = (text) => text.replace(/^import[\s\S]*?;\n/gm, '').replace(/^export (default )?/gm, '');

function loadSearchMenu() {
    const calls = [];
    const mounted = [];
    const page = { activeElement: null };
    class SearchModel {
        _createGroupOfSearchItems() {}
        _getRelativeFilterDomain(item, optionId) { return `native:${optionId}`; }
        _getFacetValues() { return ['native']; }
        _getIrFilterDescription() { return { preFavorite: { userIds: [7] }, irFilter: { user_ids: [7] } }; }
    }
    class SearchBarMenu { setup() { this.dialogService = { add: (C, p) => calls.push(['dialog', C.name, p]) }; this.notificationService = { add: (m, o) => calls.push(['notify', String(m), o.type]) }; } }
    class Component {}
    const DateTime = { DATE_MED: 'DATE_MED' };
    const context = vm.createContext({
        Component, onMounted: (callback) => mounted.push(callback), document: page, proxy: (v) => v, signal: { ref: () => () => null }, t: chain(), useProps: () => ({}),
        hasTouch: () => false, Dialog: class Dialog {}, _t: sprintf, rpcBus: { trigger: (...a) => calls.push(['bus', ...a]) },
        MultiRecordSelector: class {}, condition: (path, operator, value) => ({ type: 'condition', path, operator, value }),
        connector: (value, children) => ({ type: 'connector', value, children }), domainFromTree: (t) => t,
        user: { userId: 7 }, useService: () => ({ write: async (...a) => calls.push(['write', ...a]), searchRead: async () => [] }),
        patch, CustomFavoriteItem: class CustomFavoriteItem {}, SearchBarMenu, SearchModel, luxon: { DateTime }, ...logic,
    });
    vm.runInContext(stripModule(read(branding, 'static/src/search_menu.js'))
        + '\nglobalThis.exported = { LAST_12_MONTHS, jakhTwelveMonthsLabel, clearOtherDefaults, JakhSaveViewDialog, JakhSearchMenuFind };', context);
    return { calls, mounted, page, SearchModel, SearchBarMenu, ...context.exported };
}
const menu = loadSearchMenu();

// Words typed after a click in a list's search box search its records: the panel that opens with the click does not take the
// focus (fault found while filming, January 2027). Opened in any other way, "Find" is ready for typing.
for (const [element, focused] of [[{ classList: { contains: (name) => name === 'o_searchview_input' } }, 0], [{ classList: { contains: () => false } }, 1], [null, 1]]) {
    let count = 0;
    const find = new menu.JakhSearchMenuFind();
    Object.assign(find, { props: { value: '', onOpened() {} }, input: () => ({ focus: () => { count += 1; } }) });
    menu.mounted.length = 0;
    find.setup();
    menu.page.activeElement = element;
    menu.mounted.forEach((callback) => callback());
    check(() => assert.equal(count, focused));
}

// A relative date filter gets "Last 12 months"; its domain uses the engine's relative dates (both field shapes).
const model = new menu.SearchModel();
model.searchItems = { 1: { type: 'relativeFilter', options: [{ id: 'this_month' }] }, 2: { type: 'dateFilter' } };
model._createGroupOfSearchItems([]);
model._createGroupOfSearchItems([]);
check(() => same(model.searchItems[1].options.map((o) => o.id), ['this_month', 'jakh_last_12_months'], 'added once'));
check(() => assert.equal(model._getRelativeFilterDomain({}, 'this_month', 0), 'native:this_month', 'native options untouched'));
check(() => same(snapshot(model._getRelativeFilterDomain({ fieldName: 'date' }, 'jakh_last_12_months', 0)), {
    type: 'connector', value: '&', children: [
        { type: 'condition', path: 'date', operator: '>=', value: 'today -12m +1d' },
        { type: 'condition', path: 'date', operator: '<', value: 'today +1d' }] }));
const spanning = snapshot(model._getRelativeFilterDomain({ fieldName: 'date_start', endFieldName: 'date_end' }, 'jakh_last_12_months', -1));
check(() => assert.equal(spanning.children[0].value, 'today -12m +1d', 'starts before the period ends'));
check(() => assert.equal(spanning.children[1].children[0].path, 'date_end', 'and ends after it starts (or has no end)'));
const described = model._getIrFilterDescription({ jakhUserIds: [7, 8, 9] });
check(() => same([described.preFavorite.userIds, described.irFilter.user_ids], [[7, 8, 9], [7, 8, 9]], 'shared with the team chosen'));
check(() => same(model._getIrFilterDescription({}).irFilter.user_ids, [7], 'otherwise the native description'));
check(() => assert.equal(menu.jakhTwelveMonthsLabel({}, 0), 'Last 12 months'));

// The panel: quick dates use the view's native relative filter; Clear all deactivates every facet with one reload.
function panel(searchModel) {
    const bar = new menu.SearchBarMenu();
    bar.env = { searchModel, config: { getDisplayName: () => 'Invoices' } };
    bar.props = { dropdownState: { close: () => menu.calls.push(['close']) } };
    bar.setup();
    return bar;
}
const relItem = { id: 21, options: [] };
const nativeModel = {
    query: [{ searchItemId: 21, optionId: 'this_year' }], searchViewFields: {}, searchItems: {},
    toggleRelativeFilter: (...a) => menu.calls.push(['relative', ...a]),
};
const withDates = panel(nativeModel);
Object.defineProperty(withDates, 'displayedFilterItems', { value: [{ id: 20, type: 'dateFilter', description: 'Invoice Date', relativeItem: relItem }] });
withDates.hasActiveOption = () => true;
check(() => same(withDates.jakhQuickDates.map((c) => [c.period, c.active]),
    [['this_month', false], ['jakh_last_12_months', false], ['this_year', true]]));
withDates.jakhToggleQuickDate('jakh_last_12_months');
check(() => same(menu.calls.at(-1), ['relative', 21, 'jakh_last_12_months']));

const created = [];
const fallbackModel = {
    query: [], searchItems: {}, searchViewFields: { create_date: { type: 'datetime', string: 'Created on' } },
    createNewFilters: (filters) => created.push(...filters), deactivateGroup() {}, _notify() {}, toggleSearchItem() {},
};
const noDates = panel(fallbackModel);
Object.defineProperty(noDates, 'displayedFilterItems', { value: [] });
check(() => same(noDates.jakhDateChoices.map((c) => c.fieldName), ['create_date']));
noDates.jakhToggleQuickDate('this_month');
check(() => same(snapshot(created), [{ description: 'Created on: This month',
    domain: '[("create_date", ">=", "today =1d"), ("create_date", "<", "today =1d +1m")]', jakhQuickDate: 'create_date:this_month' }]));

const deactivated = [];
const facetModel = {
    blockNotification: false, notified: 0,
    get facets() { return [{ groupId: 4, type: 'filter', values: ['Draft'], separator: 'or' }, { groupId: 9, type: 'groupBy', values: ['Stage'], separator: '>' }]; },
    deactivateGroup(id) { deactivated.push([id, this.blockNotification]); },
    _notify() { this.notified += 1; },
};
const clearing = panel(facetModel);
clearing.jakhClearAll();
check(() => same(deactivated, [[4, true], [9, true]], 'notifications held while removing'));
check(() => assert.equal(facetModel.notified, 1, 'one reload'));
check(() => same(clearing.jakhFacets.map((f) => f.label), ['Draft', 'Stage']));

// Open by default: only my private views; my other private default stops being one.
const defaultsModel = {
    searchItems: {
        1: { id: 1, type: 'favorite', serverSideId: 101, userIds: [7], isDefault: true, description: 'Old' },
        2: { id: 2, type: 'favorite', serverSideId: 102, userIds: [7], description: 'Mine' },
        3: { id: 3, type: 'favorite', serverSideId: 103, userIds: [], isDefault: true, description: 'Everyone' },
    },
    trigger: () => menu.calls.push(['update']),
};
const defaults = panel(defaultsModel);
await defaults.jakhToggleDefault({ item: { id: 2 } });
const writes = menu.calls.filter((c) => c[0] === 'write');
check(() => same(writes.map((c) => c.slice(1)), [['ir.filters', [101], { is_default: false }], ['ir.filters', [102], { is_default: true }]],
    'never another person\'s or a shared view'));
check(() => same([defaultsModel.searchItems[1].isDefault, defaultsModel.searchItems[2].isDefault, defaultsModel.searchItems[3].isDefault], [undefined, true, true]));
check(() => assert.ok(menu.calls.some((c) => c[0] === 'bus' && c[2] === 'get_views'), 'the view cache is refreshed'));

// ---------------------------------------------------------------------------------------------------------------
// Custom filter window: plain words, common fields first, and the search model opens it with the same effect.
// ---------------------------------------------------------------------------------------------------------------
function loadFilterBuilder() {
    const calls = [];
    class DomainSelector {
        getDefaultOperator() { return 'native-op'; }
        getOperatorEditorInfo() { return { native: true }; }
        getPathEditorInfo() { return { extractProps: () => ({ path: 'x' }) }; }
        getDefaultCondition() { return 'native-default'; }
    }
    class SearchModel {}
    const getOperatorEditorInfo = (operators) => ({
        extractProps: () => ({ value: operators[0], options: operators.map((op) => [op, `engine:${op}`]) }),
        stringify: ([op]) => `engine:${op}`,
    });
    class Domain { constructor(v) { this.v = v; } toList() { return []; } }
    const context = vm.createContext({
        Component: class {}, onWillDestroy() {}, proxy: (v) => v, signal: { ref: () => () => null }, t: chain(), useProps: () => ({}),
        Dialog: class {}, Domain, DomainSelector, _t: sprintf, rpc: async () => true, formatInteger: (n) => n.toLocaleString('en-US'),
        condition: (path, operator, value) => ({ path, operator, value }), domainFromTree: (t) => JSON.stringify(t),
        treeFromDomain: () => ({ type: 'connector', children: [] }), getOperatorEditorInfo, getDefaultValue: () => '',
        user: { context: {} }, useService: () => ({}), patch, useSubEnv() {}, SearchModel, openSaveViewDialog: () => calls.push(['save']),
        domainFieldNames: logic.domainFieldNames, ...filterLogic,
    });
    vm.runInContext(stripModule(read(branding, 'static/src/filter_builder.js'))
        + '\nglobalThis.exported = { JakhFilterDomainSelector, JakhFilterBuilderDialog };', context);
    return { calls, SearchModel, ...context.exported };
}
const builder = loadFilterBuilder();
const selector = new builder.JakhFilterDomainSelector();
selector.env = { jakhFilterBuilder: { resModel: 'account.move', common: ['name', 'partner_id'] } };
const relInfo = selector.getOperatorEditorInfo({ type: 'many2one' });
check(() => same(relInfo.extractProps({}).options.map(([, label]) => String(label)),
    ['is any of', 'is none of', 'name contains', 'name does not contain', 'has a value', 'is empty']));
check(() => assert.equal(String(relInfo.stringify(['in', false])), 'is any of'));
check(() => assert.equal(relInfo.stringify(['in', true]), 'engine:in', 'a negated rule keeps the engine words'));
check(() => same(selector.getOperatorEditorInfo({ type: 'json' }), { native: true }));
const pathProps = selector.getPathEditorInfo('account.move', {}).extractProps({});
check(() => same(pathProps.sort({ zeta: { string: 'Z' }, partner_id: { string: 'Customer' }, name: { string: 'Number' } }), ['name', 'partner_id', 'zeta']));
check(() => assert.equal(selector.getPathEditorInfo('res.partner', {}).extractProps({}).sort, undefined, 'related models keep their own order'));

const opened = [];
const searchModelForDialog = Object.assign(new builder.SearchModel(), {
    resModel: 'account.move', domainEvalContext: { uid: 7 }, globalDomain: [['move_type', '=', 'out_invoice']],
    debugMode: { isActive: () => false }, env: { config: {} }, notificationService: {}, orm: {},
    searchViewFields: { name: { type: 'char', string: 'Number' }, partner_id: { type: 'many2one', string: 'Customer' }, id: { type: 'integer' } },
    searchItems: { 1: { type: 'field', fieldName: 'partner_id' }, 2: { type: 'filter', domain: "[('state', '=', 'draft')]" } },
    dialog: { add: (C, props) => opened.push(props) },
    splitAndAddDomain: (domain, groupId) => opened.push(['split', domain, groupId]),
});
searchModelForDialog.spawnCustomFilterDialog();
check(() => same(opened[0].common, ['partner_id', 'name'], 'the search\'s own fields first'));
check(() => assert.equal(opened[0].defaultConnector, '&', 'a new filter starts with "all"'));
check(() => assert.match(opened[0].domain, /"partner_id"/, 'the first rule is on the first usual field'));
opened[0].onConfirm('[("name", "ilike", "T")]');
check(() => same(opened.at(-1), ['split', '[("name", "ilike", "T")]', false], 'what it adds to the search is unchanged'));
searchModelForDialog.spawnCustomFilterDialog({ domain: '[("a", "=", 1)]', groupId: 5 });
opened.at(-1).onConfirm('[("a", "=", 1)]');
check(() => assert.equal(opened.at(-1).onConfirm, opened.at(-1).onConfirm, 'editing without change adds nothing'));
check(() => assert.ok(!opened.some((entry) => Array.isArray(entry) && entry[2] === 5)));

const dialog = new builder.JakhFilterBuilderDialog();
dialog.props = { resModel: 'account.move', context: {}, onConfirm: async () => {}, close: () => {} };
dialog.state = { domain: '[]', problems: [], message: '', busy: false, attempted: false, count: null, counting: false };
dialog.readProblems = () => [];
check(async () => assert.equal(await dialog.validate(), false));
await dialog.validate();
check(() => assert.match(String(dialog.state.message), /Add at least one rule/, 'a message, never a silent disabled button'));
dialog.state = { ...dialog.state, count: 1234, problems: [] };
check(() => assert.match(String(dialog.countLabel), /^1,234 records on this screen match/));

// ---------------------------------------------------------------------------------------------------------------
// Sidebar: a screen reached by link shows its own area; the accordion keeps only what matters open.
// ---------------------------------------------------------------------------------------------------------------
function loadSidebar() {
    const calls = [];
    const context = vm.createContext({
        Component: class {}, onMounted() {}, onPatched() {}, onWillDestroy() {}, proxy: (v) => v, signal: { ref: () => () => null },
        useEffect() {}, useListener() {}, browser: { localStorage: storage, addEventListener() {}, removeEventListener() {} },
        router: { current: {} }, routerBus: {}, PAGE_ORDER_EVENT: 'jakh-page-order', sortByPageOrder: (page, items) => items,
        useBus() {}, useService: () => ({}), patch() {}, WebClient: { components: {} }, _t: sprintf,
        employeeShortcuts: (e) => e, getSectionEntries: (service, appId) => service.tree(appId), hasUniqueBranchAction: () => false,
        iconForMenu: () => 'x', window: { matchMedia: () => ({ matches: false }) }, ...navigation,
    });
    vm.runInContext(stripModule(read(branding, 'static/src/sidebar.js')) + '\nglobalThis.exported = { JakhSidebar };', context);
    return { calls, ...context.exported };
}
const { JakhSidebar } = loadSidebar();
const sidebarCalls = [];
const productivity = { id: 1, appID: 1, xmlid: 'jakh_core.menu_area_productivity', actionID: 40, childrenTree: [{ id: 2, appID: 1, name: 'Contacts', xmlid: 'contacts.menu', actionID: 41, childrenTree: [] }] };
const finance = { id: 10, appID: 10, xmlid: 'jakh_core.menu_area_finance', actionID: 50, childrenTree: [
    { id: 30, appID: 10, name: 'Customers', childrenTree: [{ id: 11, appID: 10, name: 'Invoices', xmlid: 'account.invoices', actionID: 51, childrenTree: [] }] },
    { id: 31, appID: 10, name: 'Vendors', childrenTree: [{ id: 32, appID: 10, name: 'Bills', xmlid: 'account.bills', actionID: 52, childrenTree: [] }] },
] };
let currentApp = productivity;
const all = [productivity, productivity.childrenTree[0], finance, ...finance.childrenTree, finance.childrenTree[0].childrenTree[0], finance.childrenTree[1].childrenTree[0]];
const sidebar = new JakhSidebar();
sidebar.menuService = {
    getAll: () => all, getApps: () => [productivity, finance], getCurrentApp: () => currentApp,
    getMenuAsTree: (id) => all.find((m) => m.id === id), tree: (id) => all.find((m) => m.id === id)?.childrenTree || [],
    setCurrentMenu: (menu) => { sidebarCalls.push(['setCurrentMenu', menu.id]); currentApp = all.find((m) => m.id === menu.appID); },
};
sidebar.actionService = { currentController: { action: { id: 51 } } };
sidebar.state = { revision: 0, activeMenuId: null, expanded: { 2: true, 31: true } };
sidebar.syncSelection();
check(() => same(sidebarCalls, [['setCurrentMenu', 11]], 'Invoices opened by link moves the sidebar to its area'));
sidebar.syncSelection();
check(() => assert.equal(sidebar.state.activeMenuId, 11));
check(() => same(snapshot(sidebar.state.expanded), { 30: true }, 'only the current screen\'s group stays open'));
check(() => same(navigation.readLastScreens(storage)['jakh_core.menu_area_finance'], 'account.invoices'));
sidebar.toggleBranch({ id: 31 });
check(() => same(snapshot(sidebar.state.expanded), { 31: true, 30: true }, 'opening a group closes others, keeps the current one'));
sidebar.toggleBranch({ id: 31 });
check(() => assert.equal(sidebar.state.expanded[31], false));

// The panel's "Any other field": short list A to Z, then every field A to Z; a suggested label is not repeated.
{
    const bar = panel({ query: [], searchViewFields: {}, searchItems: {}, groupBy: [] });
    Object.defineProperty(bar, 'groupByItems', { value: [{ fieldName: 'parent_id', description: 'Company' }] });
    bar.fields = [
        ...Array.from({ length: 10 }, (_, i) => ({ name: `x_${i}_id`, string: `Field ${10 - i}`, type: 'many2one', relation: 'res.partner' })),
        { name: 'company_id', string: 'Company', type: 'many2one', relation: 'res.company' },
        { name: 'manual_im_status', string: 'IM status manually set by the user', type: 'selection' },
    ];
    const closed = bar.jakhOtherFields;
    check(() => same(closed.fields.map((f) => f.string), ['Field 1', 'Field 2', 'Field 3', 'Field 4', 'Field 5', 'Field 6']));
    check(() => assert.equal(closed.more, 4));
    bar.jakhShowAllFields();
    check(() => same(bar.jakhOtherFields.fields.map((f) => f.string), Array.from({ length: 10 }, (_, i) => `Field ${i + 1}`)));
    bar.jakhSetQuery('field 1');
    check(() => same(bar.jakhOtherFields.fields.map((f) => f.string), ['Field 1', 'Field 10']));
}

// The area as the first breadcrumb: not on the home screen, the area page itself, phones or areas without a page.
const crumbSource = stripModule(read(branding, 'static/src/area_crumb.js'));
const crumbContext = vm.createContext({ useBus() {}, useService() {}, patch() {}, render() {}, Breadcrumbs: { prototype: {} } });
vm.runInContext(crumbSource + '\nglobalThis.exported = { areaCrumbFor };', crumbContext);
const { areaCrumbFor } = crumbContext.exported;
const financeArea = { name: 'Finance & Accounting', actionID: 50 };
check(() => assert.equal(areaCrumbFor(financeArea, { id: 51 }, false), financeArea));
check(() => assert.equal(areaCrumbFor(financeArea, { id: 50 }, false), null, 'the area page itself'));
check(() => assert.equal(areaCrumbFor(financeArea, { tag: 'jakh_home' }, false), null));
check(() => assert.equal(areaCrumbFor(financeArea, { tag: 'jakh_area' }, false), null));
check(() => assert.equal(areaCrumbFor(financeArea, { id: 51 }, true), null, 'phones use the back arrow and the drawer'));
check(() => assert.equal(areaCrumbFor({ name: 'No page' }, { id: 51 }, false), null));
check(() => assert.match(read(branding, 'static/src/area_crumb.js'), /patch\(Breadcrumbs\.prototype/,
    'a prototype patch, so subclasses with their own components (CRM) get it too'));

// ---------------------------------------------------------------------------------------------------------------
// Templates, manifest, Arabic catalogue, no vendor name.
// ---------------------------------------------------------------------------------------------------------------
const manifest = read(branding, '__manifest__.py');
for (const file of ['search_menu_logic.js', 'search_menu.js', 'search_menu.xml', 'search_menu.scss', 'filter_builder_logic.js',
    'filter_builder.js', 'filter_builder.xml', 'filter_builder.scss', 'area_crumb.js', 'area_crumb.xml']) {
    check(() => assert.equal(manifest.split(`'jakh_branding/static/src/${file}'`).length, 2, `${file} is an asset once`));
}
const templates = ['search_menu.xml', 'filter_builder.xml', 'area_crumb.xml', 'sidebar.xml'].map((f) => read(branding, `static/src/${f}`)).join('\n');
check(() => assert.ok(!/odoo/i.test(templates), 'no vendor name in the templates'));
check(() => assert.match(templates, /t-inherit="web.SearchBarMenu" t-inherit-mode="extension"/));
check(() => assert.match(templates, /<span class="jakh_sidebar_label jakh_sidebar_area_label"><strong t-out="area.name"\/>/,
    'the area keeps its full native name'));
check(() => assert.match(templates, /class="jakh_sidebar_link jakh_sidebar_home jakh_sidebar_back"/));
for (const keep of ['o_filter_menu', 'o_group_by_menu', 'o_favorite_menu', 'o_add_custom_filter', 'o_menu_item']) {
    check(() => assert.ok(templates.includes(keep), `${keep} kept for existing tours`));
}
const catalog = read(branding, 'i18n/ar.po');
for (const message of ['Saved views', 'Last 12 months', 'Build a filter', 'is any of', 'Back to all apps', 'Show records that match',
    'Sharing a view shares the search only: each person still sees only the records they are allowed to see.']) {
    check(() => assert.match(catalog, new RegExp(`#\\. odoo-javascript\\n(#: code:[^\\n]+\\n)+msgid "${message.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}"\\nmsgstr "[^"\\n]*[\\u0600-\\u06ff][^"\\n]*"`), message));
}
check(() => assert.match(read(core, 'i18n/ar.po'), /msgid "Continue:"\nmsgstr "متابعة:"/));

console.log(`search panel, custom filter and navigation: ${assertions} checks passed`);
