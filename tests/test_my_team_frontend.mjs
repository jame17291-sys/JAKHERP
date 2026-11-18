/** My team (R44): filters, search and drill-down to the native records, with native-boundary spies. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../addons/jakh_resources/static/src/my_team.js', import.meta.url), 'utf8');
const template = fs.readFileSync(new URL('../addons/jakh_resources/static/src/my_team.xml', import.meta.url), 'utf8');
let opened;
let loaded;
let mountedCallback;
let registered;
let serviceMap = {};
const sprintf = (text, ...values) => values.reduce((result, value) => result.replace('%s', value), text);
const context = vm.createContext({
    Component: class {}, proxy: (value) => value, useProps: () => ({}), standardActionServiceProps: {},
    onMounted(callback) { mountedCallback = callback; },
    useService(name) { return serviceMap[name]; },
    registry: { category: (name) => ({ add(key, value) { registered = [name, key, value]; } }) },
    user: { context: { uid: 7, lang: 'en_US' } }, _t: sprintf,
    makeContext: (values) => Object.assign({}, ...values),
    rpc: async (route, params) => {
        loaded = { route, params };
        return { name: 'Time off', domain: [['state', '=', 'confirm']], useSampleModel: true,
            context: { search_default_waiting_for_me: 1, default_holiday_type: 'employee' } };
    },
});
vm.runInContext(source.replace(/^import .*;\n/gm, '').replace('export class', 'class') + '\nglobalThis.MyTeam = JakhMyTeam;', context);
assert.deepEqual(registered.slice(0, 2), ['actions', 'jakh_my_team'], 'the client action tag the server action names');

// The page root owns its scrolling (shared rule in jakh_core/static/src/home.scss).
assert.match(template, /<main class="jakh-my-team jakh-scroll-root o_action"/);

const people = [
    { id: 1, name: 'Omar Farouk', job_title: 'Project Manager', department: 'Projects', manager: '', level: 1, attention: 1, on_leave: false,
      profile: { model: 'hr.employee.public', id: 1 }, sections: [] },
    { id: 2, name: 'Bilal Chaudhry', job_title: 'Construction Manager', department: 'Site', manager: '', level: 1, attention: 0, on_leave: true,
      profile: { model: 'hr.employee.public', id: 2 }, sections: [] },
    { id: 3, name: 'Ramesh Pillai', job_title: 'Site Supervisor', department: 'Site', manager: 'Bilal Chaudhry', level: 2, attention: 0,
      on_leave: false, profile: { model: 'hr.employee.public', id: 3 }, sections: [] },
];
const page = new context.MyTeam();
page.action = { doAction: async (action) => { opened = action; } };
page.state.data = { people, parts: [{ key: 'time_off', label: 'Time off' }, { key: 'equipment', label: 'Equipment and devices' }],
    totals: { direct: 2, second: 1, on_leave: 1 }, targets: {} };
assert.deepEqual(page.people.map((person) => person.id), [1, 2, 3]);
page.setFilter('direct');
assert.deepEqual(page.people.map((person) => person.id), [1, 2]);
page.setFilter('attention');
assert.deepEqual(page.people.map((person) => person.id), [1], 'waiting for me: the people with an approval for the viewer');
page.setFilter('away');
assert.deepEqual(page.people.map((person) => person.id), [2]);
page.setFilter('all');
page.onSearch({ target: { value: '  site ' } });
assert.deepEqual(page.people.map((person) => person.id), [2, 3], 'search reads name, role, department and manager');
page.onSearch({ target: { value: 'bilal' } });
assert.deepEqual(page.people.map((person) => person.id), [2, 3], 'a manager finds the people reporting to them');
page.onSearch({ target: { value: '' } });

assert.equal(page.levelLabel(people[0]), 'Direct report');
assert.equal(page.levelLabel(people[2]), 'Reports to Bilal Chaudhry');
assert.equal(page.peopleDetail(page.state.data.totals), 'Direct: 2 · Through them: 1');
assert.equal(page.onLeaveDetail({}), 'On leave today: 0');
assert.equal(page.partsLabel(page.state.data.parts), 'Shown for your team: Time off · Equipment and devices');
assert.equal(page.initials('Layla Hassan'), 'LH');
assert.equal(page.initials('خالد المنصوري'), 'خا', 'initials work for Arabic names');

// A part with a native action: the action loads, takes the part's domain, and loses its default filters.
const domain = [['employee_id', '=', 1]];
await page.open({ model: 'hr.leave', domain, name: 'Time off · Omar Farouk', action: 'hr_holidays.hr_leave_action_action_approve_department' });
assert.equal(loaded.route, '/web/action/load');
assert.equal(loaded.params.action_id, 'hr_holidays.hr_leave_action_action_approve_department');
assert.equal(opened.domain, domain);
assert.equal(opened.name, 'Time off · Omar Farouk');
assert.equal(opened.useSampleModel, false);
assert.equal('search_default_waiting_for_me' in opened.context, false);
assert.equal(opened.context.default_holiday_type, 'employee');
assert.equal(opened.context.search_disable_custom_filters, true);
// Without an action the viewer may load: the model's own list and form, same domain.
await page.open({ model: 'hr.resume.line', domain, name: 'Experience · Omar Farouk', action: false });
assert.equal(JSON.stringify(opened), JSON.stringify({
    type: 'ir.actions.act_window', name: 'Experience · Omar Farouk', res_model: 'hr.resume.line', domain,
    views: [[false, 'list'], [false, 'form']], target: 'current' }));
opened = undefined;
await page.open(undefined);
assert.equal(opened, undefined, 'nothing to open opens nothing');
await page.openPerson(people[2]);
assert.equal(opened.res_model, 'hr.employee.public');
assert.equal(opened.res_id, 3);

// Loading: the first render does not wait for the server; an error is shown, never stale data.
let resolveData;
serviceMap = { orm: { call(model, method, args) {
    assert.equal(model, 'jakh.my.team');
    assert.equal(method, 'get_data');
    assert.equal(args.length, 0);
    return new Promise((resolve) => { resolveData = resolve; });
} }, action: {} };
const loading = new context.MyTeam();
loading.setup();
assert.equal(typeof mountedCallback, 'function');
const pending = loading.refresh();
assert.equal(loading.state.loading, true);
resolveData({ people, parts: [], totals: {}, targets: {}, manager: { name: 'Khalid Al Mansoori' }, notice: '' });
await pending;
assert.equal(loading.state.loading, false);
assert.equal(loading.state.data.manager.name, 'Khalid Al Mansoori');
loading.orm = { call: async () => { throw new Error('Access denied'); } };
await loading.refresh();
assert.equal(loading.state.error, 'Access denied');
console.log('my team frontend: ok');
