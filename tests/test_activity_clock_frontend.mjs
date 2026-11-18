/** The activity clock's panel (R44): my activities, then others' I can see; counts open the activity list. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const root = new URL('../addons/jakh_branding/', import.meta.url);
const source = fs.readFileSync(new URL('static/src/activity_clock.js', root), 'utf8');
const template = fs.readFileSync(new URL('static/src/activity_clock.xml', root), 'utf8');
const manifest = fs.readFileSync(new URL('__manifest__.py', root), 'utf8');
const catalog = fs.readFileSync(new URL('i18n/ar.po', root), 'utf8');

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

function load() {
    const calls = [];
    class Store { setup() { this.base = true; } }
    class ActivityMenu {
        openActivityGroup(group, filter, newWindow) { calls.push(['native-open', group.model, filter, newWindow]); }
        executeActivityAction(group, domain, views, context, newWindow) { calls.push(['native-execute', group.model, context, newWindow]); }
    }
    // The session's company selection (switcher): company 1 selected; the user also has 2; company 9 is not theirs.
    const user = {
        active: [1], allowed: [1, 2],
        get activeCompanies() { return this.active.map((id) => ({ id })); },
        get allowedCompanies() { return this.allowed.map((id) => ({ id })); },
        async activateCompanies(ids, options) { calls.push(['companies', [...ids], { ...options }]); this.active = [...ids]; },
    };
    const context = vm.createContext({ Store, ActivityMenu, patch, user });
    vm.runInContext(source.replace(/^import .*;\n/gm, '').replace(/export (const|function)/g, '$1')
        + '\nglobalThis.exported = { clockAction, TIMING_FILTERS, companiesToOpen };', context);
    return { calls, Store, ActivityMenu, user, ...context.exported };
}

const snapshot = (value) => JSON.parse(JSON.stringify(value));
const clock = {
    groups: [{ model: 'hr.leave', name: 'Time Off', overdue_count: 4, today_count: 0, planned_count: 1 }],
    overdue_count: 4, company_ids: [2, 1, 9], views: { list: 11, kanban: 12, search: 13 },
};
const { calls, Store, ActivityMenu, user, clockAction, TIMING_FILTERS, companiesToOpen } = load();
let assertions = 0;
const check = (fn) => { fn(); assertions += 1; };

// Others: the screen, anyone but me (or nobody yet), the timing as a removable filter.
const others = clockAction({ part: 'others', group: clock.groups[0], timing: 'overdue', clock, userId: 7 });
check(() => assert.deepEqual(snapshot(others.domain), [['res_model', '=', 'hr.leave'], '|', ['user_id', '=', false], ['user_id', '!=', 7]]));
check(() => assert.deepEqual(snapshot(others.context), { force_search_count: 1, search_default_activities_overdue: 1 }));
check(() => assert.equal(others.res_model, 'mail.activity'));
check(() => assert.equal(others.name, 'Time Off', 'the screen name, never the technical model'));
check(() => assert.deepEqual(snapshot(others.views), [[11, 'list'], [12, 'kanban'], [false, 'form']], 'the list that shows the assignee and opens the document'));
check(() => assert.deepEqual(snapshot(others.search_view_id), [13]));
// A screen row (no timing): all its open activities.
const all = clockAction({ part: 'others', group: clock.groups[0], timing: undefined, clock, userId: 7 });
check(() => assert.deepEqual(snapshot(all.context), { force_search_count: 1 }));
check(() => assert.deepEqual(Object.keys(TIMING_FILTERS), ['overdue', 'today', 'upcoming_all']));
// Mine: exactly the activities the count counts.
const mine = clockAction({ part: 'mine', group: { model: 'project.task', name: 'To-Do', activity_ids: [5, 6] }, timing: 'today', clock, userId: 7 });
check(() => assert.deepEqual(snapshot(mine.domain), [['id', 'in', [5, 6]]]));
check(() => assert.equal(mine.context.search_default_activities_today, 1));
// Without the clock data yet (first paint), nothing breaks.
const bare = clockAction({ part: 'others', group: clock.groups[0], timing: 'upcoming_all', clock: undefined, userId: 7 });
check(() => assert.deepEqual(snapshot(bare.context), { force_search_count: 1, search_default_activities_upcoming_all: 1 }));
check(() => assert.deepEqual(snapshot(bare.views), [[false, 'list'], [false, 'kanban'], [false, 'form']]));
// Companies: the current one stays first, only the user's own are added, nothing when all are selected.
check(() => assert.deepEqual(snapshot(companiesToOpen([2, 1, 9], [1], [1, 2])), [1, 2]));
check(() => assert.equal(companiesToOpen([2, 1], [1, 2], [1, 2]), null));
check(() => assert.equal(companiesToOpen(undefined, [1], [1, 2]), null));
check(() => assert.equal(companiesToOpen([9], [1], [1, 2]), null, 'never a company the user does not have'));

// The store declares the clock; the menu reads it.
const store = new Store();
store.setup();
check(() => assert.equal(store.base, true));
check(() => assert.ok('jakh_activity_clock' in store && store.jakh_activity_clock === undefined));
const actions = [];
const menu = new ActivityMenu();
Object.assign(menu, {
    store: { jakh_activity_clock: clock }, userId: 7, dropdown: { close() { actions.push(['close']); } },
    action: { doAction(action, options) { actions.push(['do', snapshot(action), snapshot(options)]); } },
});
check(() => assert.equal(menu.jakhOthersLate, true, 'a red marker when others have late activities'));
check(() => assert.equal(menu.jakhOthers.length, 1));
menu.store = { jakh_activity_clock: { ...clock, overdue_count: 0 } };
check(() => assert.equal(menu.jakhOthersLate, false, 'no marker for today or future ones'));
menu.store = {};
check(() => assert.deepEqual(snapshot(menu.jakhOthers), []));
menu.store = { jakh_activity_clock: clock };

// A count of mine opens the activity list after selecting my other company; the screen row keeps the engine's screen.
await menu.openActivityGroup({ type: 'activity', model: 'res.partner', name: 'Contact', activity_ids: [9] }, 'overdue', false);
check(() => assert.deepEqual(snapshot(calls.at(-1)), ['companies', [1, 2], { includeChildCompanies: false, reload: false }]));
check(() => assert.deepEqual(actions.slice(-2).map((row) => row[0]), ['close', 'do']));
check(() => assert.deepEqual(actions.at(-1)[1].domain, [['id', 'in', [9]]]));
check(() => assert.deepEqual(actions.at(-1)[2], { newWindow: false, clearBreadcrumbs: true }));
const companyCalls = () => calls.filter((row) => row[0] === 'companies').length;
await menu.openActivityGroup({ type: 'activity', model: 'res.partner', activity_ids: [9] }, 'all', true);
check(() => assert.deepEqual(calls.at(-1), ['native-open', 'res.partner', 'all', true]));
await menu.openActivityGroup({ type: 'activity', model: 'mail.activity', activity_ids: [3] }, 'overdue', false);
check(() => assert.deepEqual(calls.at(-1), ['native-open', 'mail.activity', 'overdue', false], 'Other activities keep the engine list'));
await menu.openActivityGroup({ type: 'meeting', model: 'calendar.event' }, 'today', false);
check(() => assert.deepEqual(calls.at(-1)[0], 'native-open'));
user.active = [2];
await menu.executeActivityAction({ model: 'res.partner' }, [], [], { search_default_activities_overdue: 1 }, false);
check(() => assert.deepEqual(snapshot(calls.slice(-2)), [['companies', [2, 1], { includeChildCompanies: false, reload: false }],
    ['native-execute', 'res.partner', { search_default_activities_overdue: 1 }, false]], 'the screen opens in every company I have'));
const before = companyCalls();
await menu.executeActivityAction({ model: 'res.partner' }, [], [], { a: 1 }, false);
check(() => assert.equal(companyCalls(), before, 'nothing to select when every company already is'));
menu.store = {};
user.active = [1];
await menu.executeActivityAction({ model: 'res.partner' }, [], [], { a: 1 }, false);
check(() => assert.equal(companyCalls(), before, 'no clock data: the selection stays'));
menu.store = { jakh_activity_clock: clock };
await menu.openOthersActivities(clock.groups[0], 'today', true);
check(() => assert.equal(actions.at(-1)[1].context.search_default_activities_today, 1));
check(() => assert.deepEqual(actions.at(-1)[2], { newWindow: true, clearBreadcrumbs: true }));

// The panel: two labelled parts, counts wired to the right timing, the marker on the clock; assets and Arabic.
for (const term of ['t-inherit="mail.ActivityMenu"', 'My activities', "Others' activities you can see", 'this.jakhOthersLate',
    "openOthersActivities(other, 'overdue'", "openOthersActivities(other, 'today'", "openOthersActivities(other, 'upcoming_all'",
    'openOthersActivities(other, undefined', 'o-jakh-ActivityMenu-othersLate']) {
    check(() => assert.ok(template.includes(term), term));
}
check(() => assert.ok(!/activityCounter/.test(template), 'the badge number is the engine\'s: mine only'));
for (const file of ['activity_clock.js', 'activity_clock.xml', 'activity_clock.scss']) {
    check(() => assert.ok(manifest.includes(`'jakh_branding/static/src/${file}'`), file));
}
for (const term of ['My activities', "Others' activities you can see", 'Others have late activities you can see', 'Late', 'Today', 'Future',
    'View all activities', 'To Assign']) {
    check(() => assert.match(catalog, new RegExp(`#\\. odoo-javascript\\n(#: [^\\n]+\\n)+msgid "${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}"\\nmsgstr "[^"]+"`), term));
}
check(() => assert.ok(!/odoo/i.test(template.replace(/@odoo|odoo-module|t-inherit="mail/g, '')), 'no vendor name in the panel'));
console.log(`Activity clock: ${assertions} assertions passed (others' domain, mine by ids, companies, marker, native fallbacks, template, assets, Arabic).`);
