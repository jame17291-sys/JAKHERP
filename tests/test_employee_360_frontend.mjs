/** Employee 360 (R45): the Overview tab loads the record's overview, orders parts needing attention first, opens the
 * native records behind a part, follows the pager, and the company switch opens the person again in their company. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../addons/jakh_resources/static/src/employee_360.js', import.meta.url), 'utf8');
const template = fs.readFileSync(new URL('../addons/jakh_resources/static/src/employee_360.xml', import.meta.url), 'utf8');
const style = fs.readFileSync(new URL('../addons/jakh_resources/static/src/employee_360.scss', import.meta.url), 'utf8');
const registered = {};
let effect;
let mounted;
let loaded;
let calls = [];
const serviceMap = {};
const sprintf = (text, ...values) => values.reduce((result, value) => result.replace('%s', value), text);
const user = {
    context: { uid: 7, lang: 'en_US' },
    activeCompanies: [{ id: 1 }], allowedCompanies: [{ id: 1 }, { id: 2 }],
    async activateCompanies(ids, options) { calls.push(['activate', ids, options]); },
};
const context = vm.createContext({
    Component: class {}, proxy: (value) => value, useProps: () => ({}), standardWidgetProps: {}, standardActionServiceProps: {},
    useEffect(callback) { effect = callback; }, untrack: (callback) => callback(), onMounted(callback) { mounted = callback; },
    useService(name) { return serviceMap[name]; },
    registry: { category: (name) => ({ add(key, value) { registered[name] = [key, value]; } }) },
    user, _t: sprintf, makeContext: (values) => Object.assign({}, ...values),
    rpc: async (route, params) => {
        loaded = { route, params };
        return { name: 'Time off', domain: [], useSampleModel: true, context: { search_default_my: 1, default_x: 1 } };
    },
});
vm.runInContext(source.replace(/^import .*;\n/gm, '').replace(/export (class|function|async function)/g, '$1')
    + '\nglobalThis.Overview = JakhEmployee360; globalThis.OpenInCompany = JakhOpenInCompany; globalThis.orderSections = orderSections;',
    context);
assert.equal(registered.view_widgets[0], 'jakh_employee_360', 'the form view widget the Overview tab names');
assert.equal(registered.actions[0], 'jakh_open_in_company', 'the client action the public profile returns');

// Parts needing attention come first; the others keep the server's order.
const ordered = context.orderSections([{ key: 'a', attention: 0 }, { key: 'b', attention: 2 }, { key: 'c', attention: 0 }, { key: 'd', attention: 1 }]);
assert.deepEqual([...ordered.map((section) => section.key)], ['b', 'd', 'a', 'c']);

// The widget loads the record's overview, and again when the pager moves to another employee.
serviceMap.orm = { async call(model, method, args) { calls.push([model, method, args]); return { sections: [], history: [], header: {} }; } };
let opened;
serviceMap.action = { async doAction(action, options) { opened = [action, options]; } };
const widget = new context.Overview();
widget.props = { record: { resId: 46 } };
widget.setup();
effect();
await new Promise((resolve) => setTimeout(resolve, 0));
assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['jakh.employee.360', 'get_data', [46]]));
assert.equal(widget.state.loading, false);
widget.props.record.resId = 47;
effect();
await new Promise((resolve) => setTimeout(resolve, 0));
assert.equal(JSON.stringify(calls.at(-1)), JSON.stringify(['jakh.employee.360', 'get_data', [47]]));
// A new record (not saved) asks for nothing.
calls = [];
widget.props.record.resId = false;
effect();
assert.equal(calls.length, 0);
assert.equal(widget.state.data, null);

// A part opens its native action with its own domain and without the action's default filters.
await widget.open({ model: 'hr.leave', domain: [['employee_id', '=', 46]], name: 'Time off · Abdul Basit', action: 'hr_holidays.x' });
assert.equal(loaded.params.action_id, 'hr_holidays.x');
assert.equal(JSON.stringify(opened[0].domain), JSON.stringify([['employee_id', '=', 46]]));
assert.equal('search_default_my' in opened[0].context, false);
assert.equal(opened[0].context.default_x, 1);
assert.equal(opened[0].useSampleModel, false);
await widget.open({ model: 'jakh.fleet.fine', domain: [['driver_employee_id', '=', 46]], name: 'Fines', action: false });
assert.equal(JSON.stringify(opened[0].views), JSON.stringify([[false, 'list'], [false, 'form']]));
assert.equal(widget.attentionLabel(2), 'Needs attention: 2');

// "Select their company": a company the user has is added to the selection (never replaced), then the person opens.
calls = [];
serviceMap.orm = { async call(model, method, args) { calls.push([model, method, args]); return { type: 'ir.actions.act_window', res_model: 'hr.employee' }; } };
const switcher = new context.OpenInCompany();
switcher.props = { action: { params: { company_id: 2, employee_id: 46 } } };
switcher.setup();
await mounted();
assert.equal(JSON.stringify(calls[0]), JSON.stringify(['activate', [1, 2], { includeChildCompanies: false, reload: false }]));
assert.equal(JSON.stringify(calls[1]), JSON.stringify(['hr.employee.public', 'action_jakh_open_profile', [[46]]]));
assert.equal(opened[1].stackPosition, 'replaceCurrentAction');
// A company the user does not have is never selected.
calls = [];
switcher.props = { action: { params: { company_id: 9, employee_id: 46 } } };
await mounted();
assert.equal(calls[0][0], 'hr.employee.public');

// RTL and phone width: logical properties only, one column at 390 px.
assert.doesNotMatch(style, /(margin|padding|border)-(left|right)|text-align:\s*(left|right)|\bleft:|\bright:/);
assert.match(style, /minmax\(#\{"min\(100%, 260px\)"\}, 1fr\)/);
assert.match(template, /<bdi class="jakh-360-date"/);
console.log('employee 360 frontend: ok');
